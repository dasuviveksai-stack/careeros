"""Static accessibility and security checks for the front-end (no browser needed)."""
import re
from html.parser import HTMLParser
from pathlib import Path

import pytest

STATIC = Path(__file__).resolve().parent.parent / "static"
HTML = (STATIC / "index.html").read_text(encoding="utf-8")
JS_FILES = sorted(STATIC.glob("*.js"))
CSS = (STATIC / "styles.css").read_text(encoding="utf-8")


class Collector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []          # (tag, attrs dict, inside_label)
        self.label_for = set()
        self._label_depth = 0
        self.inline_scripts = 0
        self._in_script = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "label":
            self._label_depth += 1
            if "for" in attrs:
                self.label_for.add(attrs["for"])
        if tag == "script":
            self._in_script = "src" not in attrs
        self.tags.append((tag, attrs, self._label_depth > 0))

    def handle_endtag(self, tag):
        if tag == "label":
            self._label_depth -= 1
        if tag == "script":
            self._in_script = False

    def handle_data(self, data):
        if self._in_script and data.strip():
            self.inline_scripts += 1


@pytest.fixture(scope="module")
def page():
    parser = Collector()
    parser.feed(HTML)
    return parser


def test_document_basics(page):
    html_tag = next(attrs for tag, attrs, _ in page.tags if tag == "html")
    assert html_tag.get("lang") == "en"
    names = {attrs.get("name") for tag, attrs, _ in page.tags if tag == "meta"}
    assert {"viewport", "description"} <= names
    assert any(tag == "main" for tag, _, _ in page.tags)
    assert 'class="skip-link" href="#main"' in HTML


def test_every_form_control_has_an_accessible_name(page):
    for tag, attrs, in_label in page.tags:
        if tag in {"input", "select", "textarea"}:
            labelled = in_label or attrs.get("id") in page.label_for or "aria-label" in attrs
            assert labelled, f"<{tag} id={attrs.get('id')}> has no label"


def test_headings_start_at_h1_once(page):
    h1s = [t for t, _, _ in page.tags if t == "h1"]
    assert len(h1s) == 1


def test_live_regions_present(page):
    roles = {attrs.get("role") for _, attrs, _ in page.tags}
    assert {"alert", "log", "status", "progressbar"} <= roles


def test_csp_compatible_markup(page):
    assert page.inline_scripts == 0, "inline <script> would be blocked by CSP"
    assert not any("style" in attrs for _, attrs, _ in page.tags), "inline style attributes break CSP"
    assert not re.search(r"\son[a-z]+\s*=", HTML), "inline event handlers are not allowed"


@pytest.mark.parametrize("path", JS_FILES, ids=lambda p: p.name)
def test_js_never_uses_unsafe_sinks(path):
    source = path.read_text(encoding="utf-8")
    for sink in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function"):
        assert sink not in source, f"{path.name} uses {sink}"


def test_css_supports_accessibility_preferences():
    assert "prefers-reduced-motion" in CSS
    assert "prefers-color-scheme: dark" in CSS
    assert ":focus-visible" in CSS
    assert "@media print" in CSS


def test_scripts_load_in_dependency_order():
    assert HTML.index("/static/logic.js") < HTML.index("/static/app.js")
