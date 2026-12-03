"""Workspace-scoped lesson and task projections for chronological views."""

import base64
import binascii
import json
from datetime import datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import DateTime, Uuid, and_, case, cast, func, or_, select
from sqlalchemy.orm import aliased

from .db import Record, now
from .errors import DomainError, require
from .service import canonical, digest, serialize


def ordered_page(db, stmt, start, scope, limit, cursor):
    """Page a nullable instant, with UUIDs breaking ties including nulls."""
    require(1 <= limit <= 100, 'validation_error', 'Limit must be between 1 and 100.')
    context = digest(canonical(scope))
    if cursor:
        try:
            require(len(cursor) <= 2000, 'validation_error', 'Invalid cursor.')
            payload = json.loads(base64.b64decode(cursor + '=' * (-len(cursor) % 4), altchars=b'-_', validate=True))
            token, raw, record_id = payload
            require(isinstance(payload, list) and token == context, 'validation_error', 'Cursor belongs to another query.')
            record_id = str(UUID(record_id))
            stamp = datetime.fromisoformat(raw) if raw is not None else None
            require(stamp is None or stamp.tzinfo is not None, 'validation_error', 'Invalid cursor.')
        except (ValueError, TypeError, AttributeError, binascii.Error):
            raise DomainError('validation_error', 'Invalid cursor.')
        if stamp is None:
            stmt = stmt.where(start.is_(None), Record.id > record_id)
        else:
            stmt = stmt.where(or_(start > stamp, and_(start == stamp, Record.id > record_id), start.is_(None)))
    rows = db.execute(stmt.order_by(start.asc().nulls_last(), Record.id).limit(limit + 1)).all()
    next_cursor = None
    if len(rows) > limit:
        record, stamp, *_ = rows[limit - 1]
        next_cursor = base64.urlsafe_b64encode(
            canonical([context, stamp.isoformat() if stamp else None, record.id]).encode()
        ).decode().rstrip('=')
    return rows[:limit], next_cursor


def lesson_page(db, workspace, actor, limit, cursor, filters, *, picker=None, ids=None):
    filters = dict(filters)
    allowed = {'archived', 'student_id', 'schedule_id', 'status', 'lesson_id', 'day', 'q'}
    require(filters.keys() <= allowed, 'validation_error', 'Unsupported lesson filter.')
    require(picker in (None, 'general', 'calendar'), 'validation_error', 'Invalid picker context.')
    student = aliased(Record)
    event = aliased(Record)
    calendar_visible = 'calendar:read' in actor.scopes
    linked_id = Record.data['calendar_event_id'].astext
    zone = workspace.timezone
    event_time = event.data['start']['dateTime'].astext
    event_date = event.data['start']['date'].astext
    event_start = func.coalesce(cast(event_time, DateTime(timezone=True)),
                               func.timezone(zone, cast(event_date, DateTime())))
    start = case((linked_id.is_(None), cast(Record.data['starts_at'].astext, DateTime(timezone=True))),
                 else_=event_start if calendar_visible else None)
    local_start = func.timezone(zone, start)
    name = student.data['display_name'].astext
    stmt = select(Record, start, name, event.data).outerjoin(student, and_(
        student.id == cast(Record.data['student_id'].astext, Uuid), student.workspace_id == Record.workspace_id,
        student.kind == 'students',
    )).outerjoin(event, and_(
        event.id == cast(linked_id, Uuid), event.workspace_id == Record.workspace_id, event.kind == 'calendar-events',
        event.data['deleted'].astext.is_distinct_from('true'), calendar_visible,
    )).where(Record.workspace_id == workspace.id, Record.kind == 'lessons')
    if ids is not None:
        stmt = stmt.where(Record.id.in_(ids))
    archived = filters.pop('archived', False)
    if not picker or ids is None:
        stmt = stmt.where(Record.archived_at.is_not(None) if archived else Record.archived_at.is_(None))
    if picker == 'calendar' and ids is None:
        stmt = stmt.where(linked_id.is_(None))
    day = filters.pop('day', 'all').lower()
    require(day in ('today', 'tomorrow', 'all'), 'validation_error', 'Invalid lesson day.')
    date = None
    if day != 'all':
        date = now().astimezone(ZoneInfo(zone)).date() + timedelta(days=day == 'tomorrow')
        stmt = stmt.where(func.date(local_start) == date)
    query = filters.pop('q', '').strip()
    require(len(query) <= 500, 'validation_error', 'Lesson search must be at most 500 characters.')
    for term in query.split():
        stmt = stmt.where(or_(
            Record.data['title'].astext.icontains(term, autoescape=True),
            name.icontains(term, autoescape=True),
            func.to_char(local_start, 'YYYY-MM-DD DD/MM/YYYY DD.MM.YYYY Mon FMMonth').icontains(term, autoescape=True),
        ))
    for key, value in filters.items():
        if key == 'lesson_id':
            stmt = stmt.where(or_(Record.data[key].astext == str(value),
                                  Record.data['lesson_ids'].contains([str(value)])))
        else:
            stmt = stmt.where(Record.data[key].astext == str(value))
    scope = ['lesson-start-v1', workspace.id, zone, calendar_visible, archived, filters, date, query, picker, ids]
    rows, next_cursor = ordered_page(db, stmt, start, scope, limit, cursor)
    items = []
    for record, _, student_name, event_data in rows:
        event_data = event_data or {}
        # Preserve provider date-only values for display while paging on the normalized instant.
        effective_start = (event_data.get('start') if record.data.get('calendar_event_id')
                           else record.data.get('starts_at'))
        if picker:
            data = {'id': record.id, 'revision': record.revision, 'title': record.data['title'],
                    'student_name': student_name, 'student_id': record.data.get('student_id'),
                    'starts_at': record.data.get('starts_at'), 'ends_at': record.data.get('ends_at')}
        else:
            data = serialize(record)
            if calendar_visible and record.data.get('calendar_event_id'):
                data.update(calendar_start=event_data.get('start'), calendar_end=event_data.get('end'))
        data['effective_start'] = effective_start
        items.append(data)
    return {'items': items, 'next_cursor': next_cursor}


def open_task_page(db, workspace_id, limit, cursor, archived, filters):
    require(not filters and not archived, 'validation_error', 'Open task view does not accept additional filters.')
    due = cast(Record.data['due_at'].astext, DateTime(timezone=True))
    stmt = select(Record, due).where(
        Record.workspace_id == workspace_id, Record.kind == 'tasks', Record.archived_at.is_(None),
        Record.data['status'].astext.in_(('todo', 'in_progress')),
    )
    rows, next_cursor = ordered_page(db, stmt, due, ['open-task-due-v1', workspace_id], limit, cursor)
    return {'items': [serialize(record) for record, _ in rows], 'next_cursor': next_cursor}
