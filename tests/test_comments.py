from test_api import login, new_ticket


def test_owner_can_comment(client):
    emp = login(client, "emp@test.com")
    url = f"/tickets/{new_ticket(client, emp)}/comments"

    res = client.post(url, json={"text": "Screen is black"}, headers=emp)

    assert res.status_code == 201
    assert client.get(url, headers=emp).json()[0]["text"] == "Screen is black"


def test_other_employee_cannot_comment(client):
    ticket_id = new_ticket(client, login(client, "a@test.com"))
    other = login(client, "b@test.com")

    res = client.post(f"/tickets/{ticket_id}/comments",
                      json={"text": "Hello"}, headers=other)

    assert res.status_code == 404