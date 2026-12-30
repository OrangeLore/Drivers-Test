"""Rebuild reviewed sign illustrations from a pinned official Alberta handbook.
Requires optional PyMuPDF. Run with --pdf pointing to the official 2026 PDF.
Only approved image paths in the source-controlled manifest are generated.
"""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import re

ROOT=Path(__file__).resolve().parents[1]

def render_adapted_route(document, asset):
    """Faithful route-number artwork; neutral factual header instead of the official wordmark."""
    import pymupdf
    # Keep the source shield and numeral exactly. The Alberta wordmark in the
    # upper region is deliberately not reproduced in the output; the licence
    # excludes official marks. Use a neutral plain-text header and border.
    source = pymupdf.Rect(*asset['source_numeral_rect_pts'])
    with pymupdf.open() as out:
        p=out.new_page(width=50,height=55)
        p.draw_rect(pymupdf.Rect(1.5,1.5,48.5,53.5), color=(0,0,0),fill=(1,1,1),width=.65)
        width=pymupdf.get_text_length('ALBERTA',fontname='hebo',fontsize=6.8)
        p.insert_text(pymupdf.Point((50-width)/2,12.0),'ALBERTA',fontsize=6.8,fontname='hebo',color=(0,0,0))
        p.show_pdf_page(pymupdf.Rect(8.1,17.4,41.4,51.5),document,
                        asset['pdf_page']-1,clip=source,keep_proportion=True)
        return p.get_pixmap(matrix=pymupdf.Matrix(4,4),alpha=False)

def render_asset(document,asset):
    import pymupdf
    if asset.get('artwork_kind')=='reference_adaptation':
        if asset.get('asset_id')!='ab-2026-route-marker' or asset.get('pdf_page')!=38:
            raise ValueError('Unknown reviewed artwork adaptation')
        if asset.get('source_numeral_rect_pts') != [25.0,179.1,58.3,213.2]:
            raise ValueError('Unknown reviewed route-marker geometry')
        pixmap=render_adapted_route(document,asset)
    elif asset.get('artwork_kind')=='official_crop':
        page=document[asset['pdf_page']-1]
        x0,y0,x1,y1=asset['rect_reference_pixels']
        # Coordinates visually reviewed on the 504 x 796 handbook rendering.
        clip=pymupdf.Rect(x0*page.rect.width/504,y0*page.rect.height/796,x1*page.rect.width/504,y1*page.rect.height/796)
        if clip.is_empty or not page.rect.contains(clip):
            raise ValueError('Crop is outside its source page')
        pixmap=page.get_pixmap(matrix=pymupdf.Matrix(4,4),clip=clip,alpha=False)
    else:
        raise ValueError('Unsupported artwork kind')
    png=pixmap.tobytes('png')
    encoded=base64.b64encode(png).decode('ascii')
    title=('Driver handbook illustration, printed page %d' % asset['printed_page']
           if asset['artwork_kind']=='official_crop' else
           'Reference-adapted Alberta route marker, printed page %d; official wordmark omitted' % asset['printed_page'])
    svg=('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d">\n'
         '<title>%s</title>\n'
         '<image width="%d" height="%d" href="data:image/png;base64,%s"/>\n</svg>\n') % (
             pixmap.width,pixmap.height,title,pixmap.width,pixmap.height,encoded)
    return png,svg

def rebuild(pdf_path, manifest_path=None, *, check_only=False):
    import pymupdf
    manifest_path=Path(manifest_path or ROOT/'tools'/'sign_assets.json')
    manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
    raw=Path(pdf_path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=manifest['source_pdf_sha256']:
        raise ValueError('Handbook checksum changed; review the source and crop positions before rebuilding')
    rendered=[]
    seen=set()
    with pymupdf.open(stream=raw,filetype='pdf') as document:
        for asset in manifest['assets']:
            name=asset['file']
            if not re.fullmatch(r'[a-z0-9-]+\.svg',name) or name in seen:
                raise ValueError('Invalid or duplicate output filename')
            seen.add(name)
            png,svg=render_asset(document,asset)
            # Never silently re-pin or replace a reviewed asset after a changed
            # source/rendering. Intentional revisions require separate visual review.
            if hashlib.sha256(png).hexdigest()!=asset['png_sha256'] or hashlib.sha256(svg.encode('utf-8')).hexdigest()!=asset['svg_sha256_lf']:
                raise ValueError('Reviewed artwork checksum changed: '+name)
            output=ROOT/'images'/name
            if output.is_symlink():
                raise ValueError('Asset is a symlink: '+name)
            if check_only and (not output.is_file() or output.read_text(encoding='utf-8')!=svg):
                raise ValueError('Bundled artwork mismatch: '+name)
            rendered.append((output,svg))
    if not check_only:
        for output,svg in rendered:
            if not output.is_file() or output.read_text(encoding='utf-8')!=svg:
                output.write_text(svg,encoding='utf-8')
    return len(rendered)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pdf',required=True)
    parser.add_argument('--check', action='store_true', help='verify source and bundled artwork without writing')
    args=parser.parse_args()
    print('%s %d reviewed handbook illustrations.' % ('Verified' if args.check else 'Rebuilt',rebuild(args.pdf,check_only=args.check)))
