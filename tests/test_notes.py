import pytest

from kitchen import config, search, todos, vault


def test_template_is_complete_and_never_overwrites():
    assert (vault.root() / ".claude/skills/morning/SKILL.md").is_file() and (vault.root() / "os/projects").is_dir()
    vault.write("os/priorities.md", "mine")
    vault.create()
    assert vault.read("os/priorities.md") == "mine"


def test_placeholders_are_not_todos():
    assert todos.everything() == {} and todos.projects() == []


def test_add_tick_and_undo_leave_the_note_as_it_was():
    p = todos.new_project("Garden shed", "Dry tools")["path"]
    before = vault.read(p)
    a = todos.add("Measure the wall", "garden", "2030-02-01")
    assert "- [ ] Measure the wall (due 2030-02-01)\n" in vault.read(p) and a["due"] == "2030-02-01"
    middle = vault.read(p)
    d = todos.change(a["id"], state="done")
    assert d["id"] == a["id"] and "09:00 Completed: Measure the wall (Garden shed)" in vault.read(vault.log_name())
    vault.undo(d["undo"])
    assert vault.read(p) == middle and "Completed" not in vault.read(vault.log_name())
    vault.undo(a["undo"])
    assert vault.read(p).split() == before.split()


def test_week_todo_goes_under_this_week():
    todos.add("Call the bank")
    text = vault.read(vault.PRIORITIES)
    assert text.index("Call the bank") < text.index("## This quarter")


def test_date_words_and_same_words_twice():
    todos.new_project("Shop")
    a, b = todos.add("Order parts", "Shop"), todos.add("Order parts", "Shop")
    assert a["id"] != b["id"]
    c = todos.change(b["id"], due="2030-03-01")
    assert c["due"] == "2030-03-01" and todos.change(b["id"], due="")["due"] == ""
    assert todos.change(a["id"], text="Order chains")["text"] == "Order chains"


def test_undo_refuses_when_the_note_changed():
    a = todos.add("Call the bank")
    vault.write(vault.PRIORITIES, "# Something else\n")
    with pytest.raises(vault.Changed):
        vault.undo(a["undo"])
    assert vault.read(vault.PRIORITIES) == "# Something else\n"


@pytest.mark.parametrize("bad", ["../outside.md", "/etc/hosts.md", ".claude/skills/morning/SKILL.md", "os/x.txt", "..\\outside.md", "os/../../x.md"])
def test_no_way_out_of_the_vault(bad):
    try:
        p = vault.path_of(bad)
    except ValueError:
        return
    assert config.VAULT in p.parents            # a backslash is an ordinary character except on Windows


def test_links_out_of_the_vault_are_not_followed(tmp_path):
    (tmp_path / "secret.md").write_text("secret")
    try:
        (vault.root() / "knowledge/link.md").symlink_to(tmp_path / "secret.md")
    except OSError:
        pytest.skip("this system does not allow links")
    assert "knowledge/link.md" not in vault.notes()
    with pytest.raises(ValueError):
        vault.read("knowledge/link.md")


def test_notes_from_windows_are_read_the_same():
    (vault.root() / "os/projects/w.md").write_bytes("# Wine\r\n\r\n- Status: active\r\n\r\n## Next actions\r\n- [ ] Buy café glasses\r\n".encode())
    t = todos.projects()[0]["todos"][0]
    assert todos.change(t["id"], state="doing")["state"] == "doing" and "[/] Buy café glasses" in vault.read("os/projects/w.md")


def test_search_finds_by_words():
    vault.new_note("knowledge", "Winter bike storage", "Clean the chain and keep batteries indoors.")
    assert search.find("storing batteries")[0]["path"] == "knowledge/winter-bike-storage.md" and search.find("zebra") == []


def test_worklog_sections():
    vault.log("done", "One")
    vault.log("done", "Two")
    vault.log("notes", "Three")
    d = vault.worklog()[0]
    assert d["done"] == ["One", "Two"] and d["notes"] == ["Three"] and d["date"] == "2030-01-30"
