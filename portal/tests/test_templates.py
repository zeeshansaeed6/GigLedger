from django.template.loader import render_to_string


def test_base_template_renders_mobile_htmx_shell():
    html = render_to_string("base.html", {"LANGUAGE_CODE": "en"})
    assert 'name="viewport"' in html
    assert "htmx.org@2.0.4" in html
    assert 'integrity="sha384-' in html
    assert 'crossorigin="anonymous"' in html
    assert "min-height: 44px" in html
    assert "overflow-x: hidden" in html
    assert "GigLedger" in html
    assert "verified income" not in html.lower()
