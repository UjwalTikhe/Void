# Desktop Assets

This directory contains assets for the desktop application.

## Custom Cursor

To use a custom cursor in the DataMentor desktop application:

1. Place your cursor image file (PNG format with transparent background) in this directory
2. Name it `custom_cursor.png`
3. Restart the application

The cursor will be automatically applied. The cursor should be:
- PNG format with transparent background
- Recommended size: 32x32 or 64x64 pixels
- The hotspot (click point) will be set to the top-left corner (0, 0)

## Supported File Locations

The application will look for `custom_cursor.png` in the following locations (in order):
1. `desktop/assets/custom_cursor.png`
2. `assets/custom_cursor.png`
3. Project root `assets/custom_cursor.png`

## Logo Assets

- `datamentor_logo.png` - Main application logo
- `datamentor_logo.ico` - Windows icon file

## Intro Video

- `intro.mp4` - Startup splash screen video (optional)
- Alternative formats: `.mov`, `.webm`, `.mkv`, `.avi`