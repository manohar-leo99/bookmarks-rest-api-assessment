import importlib
import os
from unittest.mock import patch

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from .models import Bookmark

User = get_user_model()


class BookmarkModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='alice', password='password123')
        self.other_user = User.objects.create_user(username='bob', password='password123')

    def test_create_bookmark(self):
        bookmark = Bookmark.objects.create(
            user=self.user,
            title='Django Docs',
            url='https://docs.djangoproject.com/',
            tags='django,python,docs',
        )
        self.assertEqual(bookmark.user, self.user)
        self.assertEqual(bookmark.title, 'Django Docs')
        self.assertEqual(bookmark.url, 'https://docs.djangoproject.com/')
        self.assertEqual(bookmark.tags, 'django,python,docs')
        self.assertIsNotNone(bookmark.created_at)

    def test_duplicate_url_for_same_user_raises_integrity_error(self):
        Bookmark.objects.create(
            user=self.user,
            title='First',
            url='https://example.com/',
        )
        with self.assertRaises(IntegrityError):
            Bookmark.objects.create(
                user=self.user,
                title='Duplicate',
                url='https://example.com/',
            )

    def test_same_url_allowed_for_different_users(self):
        Bookmark.objects.create(
            user=self.user,
            title='Alice Bookmark',
            url='https://example.com/',
        )
        b2 = Bookmark.objects.create(
            user=self.other_user,
            title='Bob Bookmark',
            url='https://example.com/',
        )
        self.assertEqual(Bookmark.objects.count(), 2)
        self.assertEqual(b2.user, self.other_user)

    def test_bookmark_registered_in_admin(self):
        self.assertIn(Bookmark, admin.site._registry)


class AuthTokenTests(APITestCase):
    def setUp(self):
        self.url = reverse('api-auth-token')
        self.user = User.objects.create_user(username='alice', password='password123')

    def test_valid_login_returns_token(self):
        response = self.client.post(
            self.url,
            {'username': 'alice', 'password': 'password123'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('token', response.data)
        token = Token.objects.get(user=self.user)
        self.assertEqual(response.data['token'], token.key)

    def test_invalid_password_returns_400(self):
        response = self.client.post(
            self.url,
            {'username': 'alice', 'password': 'wrong-password'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('non_field_errors', response.data)

    def test_unknown_username_returns_400(self):
        response = self.client.post(
            self.url,
            {'username': 'unknown', 'password': 'password123'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('non_field_errors', response.data)

    def test_missing_credentials_returns_400(self):
        response = self.client.post(self.url, {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('username', response.data)
        self.assertIn('password', response.data)

    def test_existing_user_token_reuse(self):
        existing_token = Token.objects.create(user=self.user)
        response = self.client.post(
            self.url,
            {'username': 'alice', 'password': 'password123'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['token'], existing_token.key)
        self.assertEqual(Token.objects.filter(user=self.user).count(), 1)


class BookmarkAPITests(APITestCase):
    def setUp(self):
        self.alice = User.objects.create_user(username='alice', password='password123')
        self.bob = User.objects.create_user(username='bob', password='password123')
        self.alice_token = Token.objects.create(user=self.alice)
        self.bob_token = Token.objects.create(user=self.bob)
        self.list_url = reverse('bookmark-list')
        self.health_url = reverse('api-health')

    def auth_as(self, token):
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')

    def test_health_endpoint_is_public(self):
        response = self.client.get(self.health_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {'status': 'ok'})

    def test_unauthenticated_requests_rejected(self):
        bm = Bookmark.objects.create(
            user=self.alice,
            title='Alice BM',
            url='https://alice.example.com/',
        )
        detail_url = reverse('bookmark-detail', args=[bm.id])

        self.assertEqual(self.client.get(self.list_url).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(
            self.client.post(self.list_url, {'title': 'T', 'url': 'https://example.com'}).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(self.client.get(detail_url).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(
            self.client.patch(detail_url, {'title': 'Updated'}, format='json').status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(self.client.delete(detail_url).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_crud_operations(self):
        self.auth_as(self.alice_token)

        # Create
        create_resp = self.client.post(
            self.list_url,
            {
                'title': 'Django',
                'url': 'https://www.djangoproject.com/',
                'tags': 'python,django',
                'user': self.bob.id,  # must be ignored
            },
            format='json',
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        bookmark_id = create_resp.data['id']
        bookmark = Bookmark.objects.get(pk=bookmark_id)
        self.assertEqual(bookmark.user, self.alice)

        # List
        list_resp = self.client.get(self.list_url)
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(list_resp.data['count'], 1)
        self.assertEqual(list_resp.data['results'][0]['title'], 'Django')

        # Retrieve
        detail_url = reverse('bookmark-detail', args=[bookmark_id])
        detail_resp = self.client.get(detail_url)
        self.assertEqual(detail_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(detail_resp.data['url'], 'https://www.djangoproject.com/')

        # Partial Update (PATCH)
        patch_resp = self.client.patch(
            detail_url,
            {'title': 'Django Framework', 'tags': 'python,web'},
            format='json',
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_resp.data['title'], 'Django Framework')
        self.assertEqual(patch_resp.data['tags'], 'python,web')

        # Delete
        delete_resp = self.client.delete(detail_url)
        self.assertEqual(delete_resp.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Bookmark.objects.filter(pk=bookmark_id).exists())

    def test_user_data_isolation(self):
        bob_bm = Bookmark.objects.create(
            user=self.bob,
            title='Bob Secret',
            url='https://bob.example.com/',
        )
        self.auth_as(self.alice_token)

        list_resp = self.client.get(self.list_url)
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(list_resp.data['count'], 0)

        detail_url = reverse('bookmark-detail', args=[bob_bm.id])
        self.assertEqual(self.client.get(detail_url).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(
            self.client.patch(detail_url, {'title': 'Hacked'}, format='json').status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(self.client.delete(detail_url).status_code, status.HTTP_404_NOT_FOUND)

    def test_url_scheme_validation(self):
        self.auth_as(self.alice_token)

        ftp_resp = self.client.post(
            self.list_url,
            {'title': 'FTP Site', 'url': 'ftp://example.com/file'},
            format='json',
        )
        self.assertEqual(ftp_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('url', ftp_resp.data)

        http_resp = self.client.post(
            self.list_url,
            {'title': 'HTTP Site', 'url': 'http://example.com/'},
            format='json',
        )
        self.assertEqual(http_resp.status_code, status.HTTP_201_CREATED)

    def test_duplicate_url_rejected_for_same_user_but_allowed_for_other(self):
        self.auth_as(self.alice_token)
        first = self.client.post(
            self.list_url,
            {'title': 'Example', 'url': 'https://example.com/'},
            format='json',
        )
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)

        dup = self.client.post(
            self.list_url,
            {'title': 'Duplicate', 'url': 'https://example.com/'},
            format='json',
        )
        self.assertEqual(dup.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('url', dup.data)

        self.auth_as(self.bob_token)
        other = self.client.post(
            self.list_url,
            {'title': 'Bob Example', 'url': 'https://example.com/'},
            format='json',
        )
        self.assertEqual(other.status_code, status.HTTP_201_CREATED)

    def test_pagination_ten_per_page(self):
        Bookmark.objects.bulk_create([
            Bookmark(user=self.alice, title=f'BM {i}', url=f'https://example.com/{i}')
            for i in range(15)
        ])
        self.auth_as(self.alice_token)

        page1 = self.client.get(self.list_url)
        self.assertEqual(page1.status_code, status.HTTP_200_OK)
        self.assertEqual(page1.data['count'], 15)
        self.assertEqual(len(page1.data['results']), 10)
        self.assertIsNotNone(page1.data['next'])

        page2 = self.client.get(f'{self.list_url}?page=2')
        self.assertEqual(page2.status_code, status.HTTP_200_OK)
        self.assertEqual(len(page2.data['results']), 5)
        self.assertIsNone(page2.data['next'])

    def test_tag_filtering(self):
        Bookmark.objects.create(
            user=self.alice,
            title='Python Docs',
            url='https://docs.python.org/',
            tags='python, docs',
        )
        Bookmark.objects.create(
            user=self.alice,
            title='Django Docs',
            url='https://docs.djangoproject.com/',
            tags='django,python',
        )
        Bookmark.objects.create(
            user=self.alice,
            title='MDN',
            url='https://developer.mozilla.org/',
            tags='javascript, web',
        )
        self.auth_as(self.alice_token)

        resp = self.client.get(f'{self.list_url}?tag=python')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['count'], 2)
        titles = {item['title'] for item in resp.data['results']}
        self.assertEqual(titles, {'Python Docs', 'Django Docs'})

    def test_tag_filtering_case_insensitive_and_missing_tags(self):
        Bookmark.objects.create(
            user=self.alice,
            title='Python Docs',
            url='https://docs.python.org/',
            tags='Python, Docs',
        )
        Bookmark.objects.create(
            user=self.alice,
            title='MDN',
            url='https://developer.mozilla.org/',
            tags='JavaScript, Web',
        )
        Bookmark.objects.create(
            user=self.alice,
            title='Untagged',
            url='https://untagged.example.com/',
            tags='',
        )
        self.auth_as(self.alice_token)

        upper_resp = self.client.get(f'{self.list_url}?tag=PYTHON')
        self.assertEqual(upper_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(upper_resp.data['count'], 1)
        self.assertEqual(upper_resp.data['results'][0]['title'], 'Python Docs')

        partial_resp = self.client.get(f'{self.list_url}?tag=java')
        self.assertEqual(partial_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(partial_resp.data['count'], 0)

        missing_resp = self.client.get(f'{self.list_url}?tag=rust')
        self.assertEqual(missing_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(missing_resp.data['count'], 0)
        self.assertEqual(missing_resp.data['results'], [])

    def test_partial_update_preserves_unmodified_fields_and_ignores_user(self):
        bm = Bookmark.objects.create(
            user=self.alice,
            title='Original Title',
            url='https://original.example.com/',
            tags='alpha,beta',
        )
        self.auth_as(self.alice_token)
        detail_url = reverse('bookmark-detail', args=[bm.id])

        resp = self.client.patch(
            detail_url,
            {'title': 'Updated Title', 'user': self.bob.id},
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['title'], 'Updated Title')
        self.assertEqual(resp.data['url'], 'https://original.example.com/')
        self.assertEqual(resp.data['tags'], 'alpha,beta')
        bm.refresh_from_db()
        self.assertEqual(bm.user, self.alice)

    def test_invalid_url_and_duplicate_url_on_patch(self):
        bm1 = Bookmark.objects.create(
            user=self.alice,
            title='First',
            url='https://first.example.com/',
        )
        bm2 = Bookmark.objects.create(
            user=self.alice,
            title='Second',
            url='https://second.example.com/',
        )
        self.auth_as(self.alice_token)
        detail_url = reverse('bookmark-detail', args=[bm2.id])

        malformed_resp = self.client.post(
            self.list_url,
            {'title': 'Bad', 'url': 'not-a-valid-url'},
            format='json',
        )
        self.assertEqual(malformed_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('url', malformed_resp.data)

        patch_invalid = self.client.patch(
            detail_url,
            {'url': 'ftp://files.example.com/'},
            format='json',
        )
        self.assertEqual(patch_invalid.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('url', patch_invalid.data)

        patch_dup = self.client.patch(
            detail_url,
            {'url': bm1.url},
            format='json',
        )
        self.assertEqual(patch_dup.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('url', patch_dup.data)

        patch_same = self.client.patch(
            detail_url,
            {'url': bm2.url, 'title': 'Second Updated'},
            format='json',
        )
        self.assertEqual(patch_same.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_same.data['title'], 'Second Updated')

    def test_pagination_across_three_pages_and_invalid_page(self):
        Bookmark.objects.bulk_create([
            Bookmark(user=self.alice, title=f'Item {i}', url=f'https://example.com/item/{i}')
            for i in range(25)
        ])
        self.auth_as(self.alice_token)

        p1 = self.client.get(self.list_url)
        self.assertEqual(p1.status_code, status.HTTP_200_OK)
        self.assertEqual(p1.data['count'], 25)
        self.assertEqual(len(p1.data['results']), 10)
        self.assertIsNone(p1.data['previous'])
        self.assertIsNotNone(p1.data['next'])

        p2 = self.client.get(f'{self.list_url}?page=2')
        self.assertEqual(p2.status_code, status.HTTP_200_OK)
        self.assertEqual(len(p2.data['results']), 10)
        self.assertIsNotNone(p2.data['previous'])
        self.assertIsNotNone(p2.data['next'])

        p3 = self.client.get(f'{self.list_url}?page=3')
        self.assertEqual(p3.status_code, status.HTTP_200_OK)
        self.assertEqual(len(p3.data['results']), 5)
        self.assertIsNotNone(p3.data['previous'])
        self.assertIsNone(p3.data['next'])

        p_invalid = self.client.get(f'{self.list_url}?page=99')
        self.assertEqual(p_invalid.status_code, status.HTTP_404_NOT_FOUND)

    def test_login_token_flow_for_create_get_patch_delete_and_bearer_rejected(self):
        # 1. Log in with valid credentials to obtain token
        login_resp = self.client.post(
            reverse('api-auth-token'),
            {'username': 'alice', 'password': 'password123'},
            format='json',
        )
        self.assertEqual(login_resp.status_code, status.HTTP_200_OK)
        token_key = login_resp.data['token']

        # 2. Bearer prefix is rejected with 401 (Token prefix is required)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token_key}')
        bearer_resp = self.client.post(
            self.list_url,
            {'title': 'Bearer Fail', 'url': 'https://bearer.example.com/'},
            format='json',
        )
        self.assertEqual(bearer_resp.status_code, status.HTTP_401_UNAUTHORIZED)

        # 3. Token prefix succeeds for POST, GET, PATCH, DELETE
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token_key}')
        create_resp = self.client.post(
            self.list_url,
            {'title': 'Postman Flow', 'url': 'https://postman.example.com/', 'tags': 'api'},
            format='json',
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        detail_url = reverse('bookmark-detail', args=[create_resp.data['id']])

        self.assertEqual(self.client.get(detail_url).status_code, status.HTTP_200_OK)
        self.assertEqual(
            self.client.patch(detail_url, {'title': 'Updated Flow'}, format='json').status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(self.client.delete(detail_url).status_code, status.HTTP_204_NO_CONTENT)


class EnvironmentSettingsTests(TestCase):
    def test_debug_defaults_to_false_and_allowed_hosts_parses_csv(self):
        import config.settings as config_settings

        env_overrides = {
            'SECRET_KEY': 'unit-test-placeholder-key',
            'ALLOWED_HOSTS': '203.0.113.10, localhost, 127.0.0.1',
        }
        try:
            with patch.dict(os.environ, env_overrides, clear=False):
                os.environ.pop('DEBUG', None)
                importlib.reload(config_settings)
                self.assertFalse(config_settings.DEBUG)
                self.assertEqual(
                    config_settings.ALLOWED_HOSTS,
                    ['203.0.113.10', 'localhost', '127.0.0.1'],
                )
                self.assertEqual(config_settings.SECRET_KEY, 'unit-test-placeholder-key')

            with patch.dict(os.environ, {**env_overrides, 'DEBUG': 'True'}, clear=False):
                importlib.reload(config_settings)
                self.assertTrue(config_settings.DEBUG)
        finally:
            importlib.reload(config_settings)
