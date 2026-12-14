"""
py2app build script — creates a proper macOS .app bundle.
Run:  python3 setup.py py2app
"""
import os
from setuptools import setup

APP     = ['main.py']

# assets/ klasöründeki tüm dosyaları topla
asset_files = []
assets_dir = os.path.join(os.path.dirname(__file__), 'assets')
if os.path.isdir(assets_dir):
    for fname in os.listdir(assets_dir):
        if not fname.startswith('.'):
            asset_files.append(os.path.join(assets_dir, fname))

ICON = os.path.join(assets_dir, 'AppIcon.icns')

OPTIONS = {
    'argv_emulation': False,
    'iconfile': ICON if os.path.exists(ICON) else None,
    'packages': ['pygame', 'src'],
    'includes': [
        'pygame', 'pygame.mixer', 'pygame.font', 'pygame.image',
        'AppKit', 'Foundation',
        'src.config', 'src.game', 'src.player', 'src.enemy',
        'src.combat', 'src.items', 'src.inventory', 'src.upgrades',
        'src.effects', 'src.audio', 'src.save_system', 'src.utils',
        'src.ui', 'src.renderer',
    ],
    'excludes': ['tkinter', 'unittest', 'email', 'html', 'http'],
    # assets/ → Contents/Resources/assets/ olarak kopyalanır
    'resources': [assets_dir],
    'plist': {
        'CFBundleName':            'Desktop Legends',
        'CFBundleDisplayName':     'Desktop Legends',
        'CFBundleIdentifier':      'com.local.desktop-legends',
        'CFBundleVersion':         '1.0.0',
        'NSHighResolutionCapable': True,
        'LSUIElement':             False,
    },
}

setup(
    app=APP,
    name='Desktop Legends',
    options={'py2app': OPTIONS},
    setup_requires=['py2app'],
)
