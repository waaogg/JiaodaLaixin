"""Serve the campus demo behind the public HTTPS reverse proxy."""
from argparse import Namespace
from http import HTTPStatus
import os

import demo


class HttpsHandler(demo.Handler):
    def allowed(self):
        return (
            self.headers.get('Host') == os.environ['CAMPUS_PUBLIC_HOST']
            and self.headers.get('Origin') in (None, 'https://' + os.environ['CAMPUS_PUBLIC_HOST'])
        )

    def do_GET(self):
        if self.path == '/healthz' and self.allowed():
            return self.send(HTTPStatus.OK, {'status':'ok','version':'campus-2.3.5'})
        return super().do_GET()


if __name__ == '__main__':
    demo.serve(Namespace(port=int(os.environ.get('CAMPUS_PORT','18789')), no_browser=True, offline=False), handler=HttpsHandler)
