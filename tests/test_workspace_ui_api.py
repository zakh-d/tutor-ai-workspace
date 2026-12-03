"""Contract coverage for PostgreSQL-backed tutor views and actions."""

import asyncio
import os
from dataclasses import replace
from datetime import datetime, timezone
from uuid import uuid4

import pytest

from app import lesson_queries, mcp as mcp_api
from app.auth import authenticate
from app.db import Session
from app.main import app
from app.service import create_record, get, workspace
from test_postgres_workflow import client, headers

pytestmark = pytest.mark.skipif(
    not (os.environ.get('SCHEDULING_INTEGRATION') or os.environ.get('RUN_INTEGRATION')),
    reason='Requires the migrated, isolated PostgreSQL test database',
)

API = '/api/v1'


def result(response, status=200):
    assert response.status_code == status, response.text
    return response.json()


def create(http, kind, **body):
    return result(http.post(f'{API}/{kind}', json=body, headers=headers()), 201)['data']


def ids(page):
    return [row['id'] for row in page['items']]


def collect(http, path, **params):
    collected = []
    for _ in range(20):
        page = result(http.get(API + path, params=params))
        collected.extend(page['items'])
        if not page['next_cursor']:
            return collected
        params['cursor'] = page['next_cursor']
    pytest.fail('Collection did not finish paging.')


def lesson(http, student, *, title='Weekly lesson', start=None, end=None, **fields):
    timing = dict(starts_at=start, ends_at=end, timezone='Europe/Warsaw') if start else {}
    return create(http, 'lessons', student_id=student['id'], title=title, **timing, **fields)


def cache_event(actor, record_id, start, *, deleted=False):
    with Session.begin() as db:
        w = workspace(db, actor)
        event = create_record(db, w.id, 'calendar-events', {'start': start, 'deleted': deleted})
        record = get(db, w.id, 'lessons', record_id)
        record.data = {**record.data, 'calendar_event_id': event.id}


def test_lesson_collection_and_picker_share_chronological_paging(client, monkeypatch):
    http, actor = client
    monkeypatch.setattr(lesson_queries, 'now', lambda: datetime(2026, 3, 28, 22, 45, tzinfo=timezone.utc))
    result(http.patch(f'{API}/workspace', headers=headers(1), json={'timezone': 'Europe/Warsaw'}))
    student = create(http, 'students', display_name='Ada Lovelace')
    other_student = create(http, 'students', display_name='Grace Hopper')
    undated = lesson(http, student)
    later = lesson(http, student, title='A later lesson', start='2026-03-29T22:15Z', end='2026-03-29T23:15Z')
    same_start = [
        lesson(http, student, start='2026-03-29T21:45Z', end='2026-03-29T22:45Z'),
        lesson(http, student, start='2026-03-29T23:45+02:00', end='2026-03-30T00:45+02:00'),
    ]
    linked = lesson(http, student, start='2026-01-01T10:00Z', end='2026-01-01T11:00Z')
    cache_event(actor, linked['id'], {'dateTime': '2026-03-29T21:50Z'})
    all_day = lesson(http, student)
    cache_event(actor, all_day['id'], {'date': '2026-03-29'})
    deleted = lesson(http, student, start='2026-01-01T10:00Z', end='2026-01-01T11:00Z')
    cache_event(actor, deleted['id'], {'date': '2026-03-21'}, deleted=True)
    archived = lesson(http, student)
    result(http.post(f"{API}/lessons/{archived['id']}/archive", headers=headers(1)))
    other = lesson(http, other_student)
    ordered_ids = [all_day['id'], *sorted(row['id'] for row in same_start), linked['id'], later['id'],
                   *sorted([undated['id'], deleted['id'], other['id']])]
    assert [row['id'] for row in collect(http, '/lessons', limit=1)] == ordered_ids
    monkeypatch.setattr(mcp_api, 'actor', lambda: actor)

    async def list_mcp_lessons():
        tool = (await mcp_api.mcp.get_tools())['lessons_list']
        return (await tool.run({'day': 'tomorrow', 'q': 'Ada', 'limit': 3})).structured_content

    mcp_page = asyncio.run(list_mcp_lessons())
    assert ids(mcp_page) == ordered_ids[:3]
    assert mcp_page['next_cursor']
    assert [row['id'] for row in collect(http, '/lesson-options', limit=2)] == ordered_ids
    assert ids(result(http.get(f'{API}/lessons', params={'day': 'tomorrow'}))) == ordered_ids[:4]
    assert ids(result(http.get(f'{API}/lessons', params={'day': 'today'}))) == []
    assert ids(result(http.get(f'{API}/lessons', params={'student_id': other_student['id']}))) == [other['id']]
    assert ids(result(http.get(f'{API}/lessons', params={'archived': 'true'}))) == [archived['id']]
    assert ids(result(http.get(f'{API}/lesson-options', params={'context': 'calendar'}))) == [
        item for item in ordered_ids if item not in (all_day['id'], linked['id'], deleted['id'])
    ]
    matches = result(http.get(f'{API}/lesson-options', params={'q': 'Ada Weekly 2026-03-29'}))
    assert ids(matches) == ordered_ids[:4]
    assert matches['items'][0]['student_name'] == 'Ada Lovelace'
    assert matches['items'][0]['effective_start'] == {'date': '2026-03-29'}
    assert ids(result(http.get(f'{API}/lesson-options', params={'student_id': other_student['id']}))) == [other['id']]
    assert ids(result(http.get(f'{API}/lesson-options', params={'ids': [archived['id'], linked['id']], 'context': 'calendar'}))) == [linked['id'], archived['id']]
    assert not result(http.get(f'{API}/lesson-options', params={'q': '%_'}))['items']

    page = result(http.get(f'{API}/lessons', params={'limit': 1}))
    cursor = page['next_cursor']
    for params in ({'cursor': cursor, 'day': 'tomorrow'}, {'cursor': cursor, 'status': 'planned'},
                   {'cursor': 'bad!'}, {'day': 'yesterday'}, {'q': 'a' * 501},
                   {'unsupported': 'value'}, {'limit': 0}, {'ids': 'bad'}):
        result(http.get(f'{API}/lessons', params=params), 422)
    old_cursor = lesson_queries.base64.urlsafe_b64encode(
        lesson_queries.canonical(['old-created-at-context', undated['created_at'], undated['id']]).encode(),
    ).decode()
    result(http.get(f'{API}/lessons', params={'cursor': old_cursor}), 422)

    app.dependency_overrides[authenticate] = lambda: replace(actor, scopes=actor.scopes - {'calendar:read'})
    hidden = result(http.get(f'{API}/lesson-options', params={'ids': [linked['id'], all_day['id']]}))
    assert all(row['effective_start'] is None for row in hidden['items'])
    result(http.get(f'{API}/lessons', params={'cursor': cursor}), 422)
    app.dependency_overrides[authenticate] = lambda: replace(actor, subject=str(uuid4()))
    assert not result(http.get(f'{API}/lesson-options', params={'ids': [linked['id']]}))['items']
    result(http.get(f'{API}/lessons', params={'cursor': cursor}), 422)


def test_open_tasks_page_filters_before_ordering_and_paging(client):
    http, _ = client
    undated = create(http, 'tasks', title='Undated')
    future = create(http, 'tasks', title='Later', due_at='2026-03-30T12:00Z')
    soon = create(http, 'tasks', title='Soon', status='in_progress', due_at='2026-03-29T12:00Z')
    create(http, 'tasks', title='Done', status='done', due_at='2026-03-28T12:00Z')
    archived = create(http, 'tasks', title='Archived', due_at='2026-03-28T12:00Z')
    result(http.post(f"{API}/tasks/{archived['id']}/archive", headers=headers(1)))
    assert [row['id'] for row in collect(http, '/tasks', view='open', limit=1)] == [
        soon['id'], future['id'], undated['id'],
    ]
    first = result(http.get(f'{API}/tasks', params={'view': 'open', 'limit': 1}))
    result(http.get(f'{API}/tasks', params={'cursor': first['next_cursor']}), 422)
    result(http.get(f'{API}/tasks', params={'view': 'open', 'status': 'todo'}), 422)


@pytest.mark.parametrize(('kind', 'initial', 'targets', 'rejected'), [
    ('lessons', 'planned', ['completed', 'cancelled'], 'planned'),
    ('lessons', 'completed', ['planned'], 'cancelled'),
    ('lessons', 'cancelled', ['planned'], 'completed'),
    ('tasks', 'todo', ['in_progress', 'done'], 'todo'),
    ('tasks', 'in_progress', ['done', 'todo'], 'in_progress'),
    ('tasks', 'done', ['todo'], 'in_progress'),
])
def test_status_actions_share_policy_preconditions_and_audit(client, kind, initial, targets, rejected):
    http, actor = client
    student = create(http, 'students', display_name='Status student')
    for target in targets:
        row = (lesson(http, student, notes='Keep these notes', status=initial) if kind == 'lessons'
               else create(http, kind, title='Task', status=initial, description='Keep this description'))
        path = f"{API}/{kind}/{row['id']}"
        action = path + '/status-action'
        body = {'status': target}
        detail = result(http.get(path))['data']
        assert [item['status'] for item in detail['status_actions']] == targets
        result(http.post(action, json=body), 428)
        result(http.post(action, headers=headers(), json=body), 428)
        result(http.post(action, headers=headers(2), json=body), 409)
        result(http.post(action, headers=headers(1), json={'status': rejected}), 409)
        result(http.post(action, headers=headers(1), json={**body, 'title': 'Overwrite attempt'}), 422)
        app.dependency_overrides[authenticate] = lambda: replace(actor, scopes=actor.scopes - {'workspace:write'})
        assert result(http.get(path))['data']['status_actions'] == []
        result(http.post(action, headers=headers(1), json=body), 403)
        app.dependency_overrides[authenticate] = lambda: actor
        key = headers(1)
        change = result(http.post(action, headers=key, json=body))
        assert change['data']['status'] == target
        assert change['data']['title'] == row['title']
        assert change['revision'] == 2
        assert result(http.post(action, headers=key, json=body)) == change
        result(http.post(action, headers=key, json={'status': rejected}), 409)
        history = result(http.get(f'{API}/history', params={'entity_id': row['id']}))['items']
        revisions = {item['revision']: item for item in history}
        assert set(revisions) == {1, 2}
        assert revisions[2]['operation_id'] == change['operation_id']
        assert revisions[2]['before']['data']['status'] == initial
        result(http.post(path + '/archive', headers=headers(2)))
        assert result(http.get(path))['data']['status_actions'] == []
        result(http.post(action, headers=headers(3), json={'status': initial}), 409)
        app.dependency_overrides[authenticate] = lambda: replace(actor, subject=str(uuid4()))
        result(http.post(action, headers=headers(3), json=body), 404)
        app.dependency_overrides[authenticate] = lambda: actor


def test_assignment_status_actions_do_not_replace_the_submission(client):
    http, actor = client
    student = create(http, 'students', display_name='Assigned student')
    template = create(http, 'homework-templates', title='Exercise', instructions='Explain',
                      questions=[{'id': str(uuid4()), 'type': 'written_response', 'prompt': 'How?', 'points': 1, 'rubric': 'Explain why.'}])
    assignment = result(http.post(f"{API}/homework-templates/{template['id']}/publish",
                                  headers=headers(1), json={'student_id': student['id']}), 201)['data']
    path = f"{API}/assignments/{assignment['id']}"
    attempts = result(http.get(path + '/submissions'))
    for revision, target in enumerate(('closed', 'open'), 1):
        assert [item['status'] for item in result(http.get(path))['data']['status_actions']] == [target]
        key = headers(revision)
        changed = result(http.patch(path, headers=key, json={'status': target}))
        assert changed['data']['status'] == target
        assert result(http.patch(path, headers=key, json={'status': target})) == changed
    assert result(http.get(path + '/submissions')) == attempts
    app.dependency_overrides[authenticate] = lambda: replace(actor, scopes=actor.scopes - {'assignments:publish'})
    assert result(http.get(path))['data']['status_actions'] == []
    result(http.patch(path, headers=headers(3), json={'status': 'closed'}), 403)
