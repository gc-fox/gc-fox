from unittest.mock import MagicMock, patch

import requests
from django.test import TestCase

from geocaches.models import TreasureCollection
from geocaches.services import treasures

PAGE = '<script id="digital-treasure-config" type="application/json">{"accessToken":"tok"}</script>'
CARD = '<div data-id="1" data-title="Egg hunt" data-found="7" data-total="7" data-iscompleted="true"></div>'
SESSION = "geocaches.sync.gc_web.session."


def _resp(text="", json=None, status=200):
    r = MagicMock(text=text, status_code=status, url="https://www.geocaching.com/play/treasure")
    if json is None:
        r.json.side_effect = ValueError("Expecting value")
    else:
        r.json.return_value = json
    if status >= 400:
        r.raise_for_status.side_effect = requests.HTTPError(f"{status} Error")
    return r


def _session(page=PAGE, active=None, grid=None):
    s = MagicMock()
    s.get.return_value = _resp(page)
    active = active or _resp(json={"accordionHtml": ""})
    grid = grid or _resp(CARD)
    s.post.side_effect = lambda url, **kw: active if url.endswith("GetActiveCollections") else grid
    return s


class TreasureRefreshTests(TestCase):
    def setUp(self):
        TreasureCollection.objects.create(collection_id=99, name="Stored", found=3, total=5)

    def _refresh(self, *sessions):
        with (patch(SESSION + "get_session", side_effect=sessions),
              patch(SESSION + "reset_session") as self.reset):
            return treasures.refresh()

    def _assert_untouched(self):
        self.assertEqual(list(TreasureCollection.objects.values_list("name", "found")), [("Stored", 3)])

    def test_success_replaces_the_stored_collections(self):
        s = _session()
        self.assertEqual(self._refresh(s), {"total": 1})
        self.assertEqual(TreasureCollection.objects.get().name, "Egg hunt")
        self.assertEqual(s.post.call_args.kwargs["headers"]["AccessToken"], "tok")

    def test_expired_session_logs_in_again(self):
        self.assertEqual(self._refresh(_session(page="<form>sign in</form>"), _session()), {"total": 1})
        self.reset.assert_called_once()

    def test_dropped_connection_logs_in_again(self):
        dropped = MagicMock()
        dropped.get.side_effect = requests.ConnectionError("Connection aborted.")
        self.assertEqual(self._refresh(dropped, _session()), {"total": 1})

    def test_no_token_keeps_the_stored_collections(self):
        with self.assertRaises(RuntimeError):
            self._refresh(_session(page=""), _session(page=""))
        self._assert_untouched()

    def test_rejected_lists_keep_the_stored_collections(self):
        denied = _resp("<html>", status=403)
        for kw in ({"active": denied}, {"grid": denied}):
            with self.subTest(kw), self.assertRaises(requests.HTTPError):
                self._refresh(_session(**kw))
            self._assert_untouched()

    def test_empty_lists_keep_the_stored_collections(self):
        with self.assertRaises(RuntimeError):
            self._refresh(_session(grid=_resp("<div></div>")))
        self._assert_untouched()
