import asyncio

import pytest
from httpx import ASGITransport, AsyncClient

from app.config import settings
from app.main import app


@pytest.mark.parametrize('client_id', ('tutor-web', 'tutor-staging-web'))
def test_browser_auth_config_is_public_and_uses_runtime_settings(monkeypatch, client_id):
    async def get_config():
        async with AsyncClient(transport=ASGITransport(app=app), base_url='http://test') as client:
            return await client.get('/public/v1/auth-config')

    issuer = 'https://auth.example.test/sso/realms/tutor'
    with monkeypatch.context() as env:
        env.setenv('KEYCLOAK_ISSUER', issuer)
        env.setenv('TUTOR_CLIENT_ID', client_id)
        env.setenv('GOOGLE_CLIENT_SECRET', 'test-only-secret')
        settings.cache_clear()
        try:
            response = asyncio.run(get_config())
        finally:
            settings.cache_clear()
    assert response.status_code == 200
    assert response.headers['cache-control'] == 'no-store'
    assert response.json() == {'issuer': issuer, 'client_id': client_id}
