
from worldscope import __version__


def test_project_version():
    """Verify the WorldScope AI package version."""
    assert __version__ == "0.1.0"


def test_package_import():
    """Verify that the WorldScope AI package is importable."""
    import worldscope

    assert worldscope is not None
