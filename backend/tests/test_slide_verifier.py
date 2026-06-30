"""Tests for slide_verifier — parity with legacy _verify_slide behavior."""

from src.services.verifier.slide_verifier import verify_slide

_VALID_HTML = """
<section>
  <h1>测试标题用于校验</h1>
  <p>这是一段足够长的中文正文内容，用于满足规则校验对汉字数量的最低要求，确保页面信息充实可读。</p>
  <ul><li>要点一：人工智能发展趋势</li></ul>
</section>
"""


def test_verify_slide_passes_valid_html():
    page = {"index": 1, "bullet_points": ["要点一：人工智能发展趋势"]}
    plan = {"layout_type": "content"}
    result = verify_slide(_VALID_HTML, plan, page, slide_index=1)
    assert result.passed is True
    assert result.issues == ()
    assert result.failed_artifact == "slide_page_1"
    assert result.retryable is False


def test_verify_slide_fails_empty_html():
    result = verify_slide("", {}, {"index": 2}, slide_index=2)
    assert result.passed is False
    assert "HTML 为空" in result.issues
    assert result.retryable is True
    assert result.repair_action == "regenerate_slide"
    assert result.failed_artifact == "slide_page_2"


def test_verify_slide_fails_missing_section():
    html = "<div><h1>标题</h1><p>足够长的中文正文内容用于测试校验规则对汉字数量的最低要求。</p></div>"
    result = verify_slide(html, {"layout_type": "content"}, {"index": 1}, slide_index=1)
    assert result.passed is False
    assert any("section" in i for i in result.issues)


def test_verify_slide_fails_missing_bullet():
    page = {"index": 3, "bullet_points": ["必须出现的大纲要点"]}
    html = """
    <section>
      <h1>标题</h1>
      <p>足够长的中文正文内容用于测试校验规则对汉字数量的最低要求，确保页面通过字数检查。</p>
    </section>
    """
    result = verify_slide(html, {"layout_type": "content"}, page, slide_index=3)
    assert result.passed is False
    assert any("大纲要点未呈现" in i for i in result.issues)


def test_verify_slide_cover_layout_lower_char_threshold():
    html = "<section><h1>封面</h1><p>简短封面说明文字即可通过。</p></section>"
    result = verify_slide(html, {"layout_type": "cover"}, {"index": 1}, slide_index=1)
    assert result.passed is True


def test_verify_slide_to_dict_shape():
    result = verify_slide("", {}, {"index": 1}, slide_index=1)
    d = result.to_dict()
    assert set(d.keys()) == {
        "passed",
        "failed_artifact",
        "reason",
        "retryable",
        "repair_action",
        "issues",
    }
