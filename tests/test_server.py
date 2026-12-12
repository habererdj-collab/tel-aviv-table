"""Regression tests for the small Python HTTP API (no external dependencies)."""
import json
import threading
import unittest
from functools import partial
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import server


class ServerSecurityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http = ThreadingHTTPServer(('127.0.0.1', 0), partial(server.Handler, directory=server.ROOT / 'public'))
        cls.thread = threading.Thread(target=cls.http.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = 'http://127.0.0.1:' + str(cls.http.server_port)

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.http.server_close()
        cls.thread.join(timeout=3)

    def request(self, path, *, key=None):
        headers={'Content-Type': 'application/json'}
        if key is not None:
            headers['X-Upload-Key'] = key
        request=Request(self.base+path, data=b'{}', method='POST', headers=headers)
        try:
            with urlopen(request, timeout=3) as response:
                return response.status, json.load(response)
        except HTTPError as err:
            raw = err.read()
            try:
                return err.code, json.loads(raw)
            except ValueError:
                # Unknown paths receive the standard HTML 404 body.
                return err.code, {'error': raw.decode('utf-8', errors='replace')}

    def test_healthy(self):
        with urlopen(self.base+'/healthz',timeout=3) as response:
            self.assertEqual(json.load(response),{'status':'ok'})

    def test_uploads_disabled_by_default(self):
        with patch.object(server, 'MENU_UPLOAD_KEY', ''):
            status, body=self.request('/menus')
            self.assertEqual(status,403)
            self.assertIn('not enabled',body['error'])
            with urlopen(self.base+'/app-config.json',timeout=3) as response:
                self.assertEqual(json.load(response),{'uploadsEnabled':False})

    def test_authentication_is_enforced_before_payload_processing(self):
        with patch.object(server, 'MENU_UPLOAD_KEY', 'example-not-production-key'):
            self.assertEqual(self.request('/menus')[0],401)
            self.assertEqual(self.request('/menus',key='wrong')[0],401)
            with urlopen(self.base+'/app-config.json',timeout=3) as response:
                self.assertEqual(json.load(response),{'uploadsEnabled':True})

    def test_unknown_post_path_does_not_accept_uploads(self):
        with patch.object(server, 'MENU_UPLOAD_KEY', 'example-not-production-key'):
            self.assertEqual(self.request('/not-menus',key='example-not-production-key')[0],404)


if __name__ == '__main__':
    unittest.main()
