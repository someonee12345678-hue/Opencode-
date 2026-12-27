"""Fixture HARs for the mapper tests: token-then-search, paginated list."""

TOKEN_THEN_SEARCH = {
    "log": {"entries": [
        {"request": {"method": "GET",
                     "url": "https://api.example.test/v1/session",
                     "headers": [], "postData": {}},
         "response": {"status": 200,
                      "content": {"text": '{"token":"sess-abc123"}'}}},
        {"request": {"method": "GET",
                     "url": "https://api.example.test/v1/search?q=pipes",
                     "headers": [{"name": "X-Session", "value": "sess-abc123"}],
                     "postData": {}},
         "response": {"status": 200,
                      "content": {"text": '{"results":[{"id":7,"name":"pipe"}],"token":"sess-abc123"}'}}},
    ]}
}

PAGINATED_LIST = {
    "log": {"entries": [
        {"request": {"method": "GET",
                     "url": "https://api.example.test/v1/items?page=1",
                     "headers": [], "postData": {}},
         "response": {"status": 200,
                      "content": {"text": '{"page":1,"next_id":42,"items":[{"id":11,"title":"a"},{"id":12,"title":"b"}]}'}}},
        {"request": {"method": "GET",
                     "url": "https://api.example.test/v1/items/42",
                     "headers": [], "postData": {}},
         "response": {"status": 200,
                      "content": {"text": '{"id":42,"title":"next page","items":[{"id":13,"title":"c"}]}'}}},
    ]}
}
