from test_api import login


def add(client, headers, title):
    client.post("/tickets", json={"title": title}, headers=headers)


def titles(client, headers, query):
    res = client.get(f"/tickets?{query}", headers=headers)
    return [ticket["title"] for ticket in res.json()]


def test_search_finds_own_only(client):
    emp = login(client, "emp@test.com")
    add(client, emp, "Laptop broken")
    add(client, emp, "Mouse broken")
    add(client, login(client, "other@test.com"), "Laptop slow")

    assert titles(client, emp, "search=LAPTOP") == ["Laptop broken"]


def test_filter_by_status(client):
    emp = login(client, "emp@test.com")
    add(client, emp, "Laptop broken")

    assert titles(client, emp, "status=open") == ["Laptop broken"]
    assert titles(client, emp, "status=closed") == []


def test_pages(client):
    emp = login(client, "emp@test.com")
    for name in ["One", "Two", "Three"]:
        add(client, emp, name)

    assert titles(client, emp, "page=1&size=2") == ["One", "Two"]
    assert titles(client, emp, "page=2&size=2") == ["Three"]