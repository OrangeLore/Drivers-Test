#!/usr/bin/env python3
"""Legacy SVG validation helpers. Direct downloads into built-in sign assets are retired.
Use a checksum-verified official handbook and its reviewed source profile instead.
Unreviewed external sign artwork must never override an Alberta study image.
"""
import json, os, re, urllib.request, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
IMAGES = os.path.join(os.path.dirname(HERE), "images")
SOURCES = os.path.join(HERE, "sign_sources.json")

def validate_source(filename, url):
    parsed = urllib.parse.urlsplit(url)
    if not re.fullmatch(r'[a-zA-Z0-9_-]+\.svg', filename) or parsed.scheme != 'https' or parsed.hostname not in ('commons.wikimedia.org', 'upload.wikimedia.org') or parsed.username or parsed.password or parsed.port not in (None, 443):
        raise ValueError('Only safe SVG filenames and HTTPS Wikimedia sources are allowed')

def validate_svg(data):
    from defusedxml import ElementTree as ET
    text = data.decode('utf-8')
    # Parse only UTF-8 text after rejecting NULs and all DTD/entity declarations.
    # This prevents entity expansion and alternate-encoding declaration bypasses.
    if '\x00' in text or '<!DOCTYPE' in text.upper() or '<!ENTITY' in text.upper():
        raise ValueError('SVG declarations are not allowed')
    root = ET.fromstring(text)
    if root.tag.split('}')[-1] != 'svg':
        raise ValueError('SVG required')
    for element in root.iter():
        if element.tag.split('}')[-1].lower() in ('script', 'foreignobject', 'iframe', 'style', 'animate', 'set', 'animatetransform', 'animatemotion'):
            raise ValueError('Active SVG content is not allowed')
        for key, value in element.attrib.items():
            name = key.split('}')[-1].lower()
            embedded_png = element.tag.split('}')[-1] == 'image' and bool(re.fullmatch(r'data:image/png;base64,[A-Za-z0-9+/]+=*', value))
            if embedded_png:
                import base64
                if not base64.b64decode(value.split(',', 1)[1], validate=True).startswith(bytes.fromhex('89504e470d0a1a0a')):
                    raise ValueError('Embedded image must be a PNG')
            if name.startswith('on') or (name in ('href', 'src') and not value.startswith('#') and not embedded_png) or 'javascript:' in value.lower() or re.search(r'url\(\s*[\'"]?[^#]', value, re.I):
                raise ValueError('External or active SVG attributes are not allowed')

def main():
    # Even a recognized filename and a safe SVG do not prove jurisdiction,
    # visual correctness, licence, or question association. Fail before I/O.
    raise SystemExit('Direct sign downloads are disabled. Rebuild the reviewed official source profile instead.')

if __name__ == "__main__":
    main()
