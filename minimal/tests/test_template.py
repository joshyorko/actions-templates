def test_actions() -> None:
    from greeting_actions import greet

    assert greet() == "Hello world!\n"
