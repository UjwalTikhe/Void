"""Optional desktop widgets.

The startup shell does not eagerly import the legacy filesystem explorer or
any other optional component.  Keeping this package light avoids accidental
repository scans and makes imports safe on a clean installation.
"""

from app.components.loading_spinner import CircularProgress, LoadingSpinner, LoadingWidget

__all__ = ["CircularProgress", "LoadingSpinner", "LoadingWidget"]
