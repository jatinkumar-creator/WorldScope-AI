
import pytest

from worldscope.ingestion.article.content_extractor import (
    ArticleContentExtractor,
    ContentExtractionError,
)


@pytest.fixture
def extractor():
    return ArticleContentExtractor()


def test_extract_article_title_and_content(extractor):
    """Extract the title and paragraphs from an article."""

    html = """
    <html>
        <head>
            <title>Technology News</title>
        </head>
        <body>
            <article>
                <h1>Artificial Intelligence</h1>
                <p>AI is transforming industries.</p>
                <p>It is changing modern technology.</p>
            </article>
        </body>
    </html>
    """

    title, content = extractor.extract(html)

    assert title == "Technology News"
    assert "Artificial Intelligence" in content
    assert "AI is transforming industries." in content
    assert "It is changing modern technology." in content


def test_extract_removes_scripts_and_styles(extractor):
    """Ignore scripts and styles when extracting content."""

    html = """
    <html>
        <head>
            <title>Test Article</title>
            <style>body { color: red; }</style>
        </head>
        <body>
            <script>alert('test');</script>
            <article>
                <p>Actual article content.</p>
            </article>
        </body>
    </html>
    """

    title, content = extractor.extract(html)

    assert title == "Test Article"
    assert "Actual article content." in content
    assert "alert" not in content
    assert "color: red" not in content


def test_extract_removes_navigation_and_footer(extractor):
    """Ignore navigation and footer content."""

    html = """
    <html>
        <head><title>News</title></head>
        <body>
            <nav>Home Politics Sports</nav>
            <article>
                <p>Main article content.</p>
            </article>
            <footer>Copyright information.</footer>
        </body>
    </html>
    """

    _, content = extractor.extract(html)

    assert "Main article content." in content
    assert "Home Politics Sports" not in content
    assert "Copyright information." not in content


def test_extract_uses_main_when_article_is_missing(extractor):
    """Use the main element when article is unavailable."""

    html = """
    <html>
        <head><title>Main News</title></head>
        <body>
            <main>
                <h1>Main heading</h1>
                <p>Main content paragraph.</p>
            </main>
        </body>
    </html>
    """

    title, content = extractor.extract(html)

    assert title == "Main News"
    assert "Main heading" in content
    assert "Main content paragraph." in content


def test_extract_accepts_bytes(extractor):
    """Accept HTML provided as bytes."""

    html = b"""
    <html>
        <head><title>Bytes Test</title></head>
        <body>
            <article>
                <p>Extracted from bytes.</p>
            </article>
        </body>
    </html>
    """

    title, content = extractor.extract(html)

    assert title == "Bytes Test"
    assert "Extracted from bytes." in content


def test_extract_rejects_empty_html(extractor):
    """Reject empty HTML input."""

    with pytest.raises(ValueError, match="empty"):
        extractor.extract("")


def test_extract_rejects_invalid_input_type(extractor):
    """Reject unsupported input types."""

    with pytest.raises(TypeError, match="bytes or a string"):
        extractor.extract(123)


def test_extract_rejects_html_without_article_body(extractor):
    """Reject pages without readable article text."""

    html = """
    <html>
        <head><title>Empty Article</title></head>
        <body>
            <nav>Home About Contact</nav>
            <footer>Copyright</footer>
        </body>
    </html>
    """

    with pytest.raises(ContentExtractionError, match="body"):
        extractor.extract(html)



def test_extract_preserves_blockquotes_and_lists(extractor):
    html = """
    <html>
        <body>
            <article>
                <p>Opening paragraph.</p>
                <blockquote>Important quoted statement.</blockquote>
                <ul>
                    <li>First item</li>
                    <li>Second item</li>
                </ul>
                <ol>
                    <li>Numbered item</li>
                </ol>
            </article>
        </body>
    </html>
    """

    _, content = extractor.extract(html)

    assert "Opening paragraph." in content
    assert "Important quoted statement." in content
    assert "• First item" in content
    assert "• Second item" in content
    assert "1. Numbered item" in content


def test_extract_rejects_oversized_html():
    extractor = ArticleContentExtractor(max_html_bytes=20)

    with pytest.raises(ContentExtractionError, match="size limit"):
        extractor.extract("<article>Very long article content</article>")


def test_extract_rejects_oversized_extracted_content():
    extractor = ArticleContentExtractor(max_content_chars=10)

    html = "<article><p>This article is too long.</p></article>"

    with pytest.raises(ContentExtractionError, match="size limit"):
        extractor.extract(html)


def test_extractor_rejects_invalid_size_configuration():
    with pytest.raises(ValueError):
        ArticleContentExtractor(max_html_bytes=0)

    with pytest.raises(ValueError):
        ArticleContentExtractor(max_content_chars=0)
