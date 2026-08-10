"""Build a double-clickable macOS .app bundle with py2app.

Run: python3 -m pip install py2app && python3 setup_app.py py2app
"""

from setuptools import setup


APP = ["capcut_subtitles/app.py"]
OPTIONS = {
    "argv_emulation": True,
    "packages": ["capcut_subtitles"],
    "plist": {
        "CFBundleName": "CapCut Subtitle Formatter",
        "CFBundleDisplayName": "CapCut Subtitle Formatter",
        "CFBundleIdentifier": "com.devriez.capcut-subtitles",
        "CFBundleShortVersionString": "0.1.0",
    },
}

setup(app=APP, options={"py2app": OPTIONS}, setup_requires=["py2app"])
