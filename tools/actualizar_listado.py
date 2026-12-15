#!/usr/bin/env python3
"""My Brutalist Map. Conversión local del libro de revisión, sin conexión ni comandos Git."""
from __future__ import annotations

import hashlib
import json
import math
import os
import posixpath
import re
import sys
import tempfile
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MASTER = ROOT / 'private' / 'Control_def.xlsx'
INDEX = ROOT / 'index.html'
DATA = ROOT / 'assets' / 'data' / 'buildings-data.js'
# Contenido de la portada con esfera de MyBrutalistMap/My-Brutalist-Map, sin BOM y con LF.
HOME_SHA = '06e2a279c0486854dfb0681d17b1e2c85bc5e69430801133fccbad19dde1faf2'
S = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
RID = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'
HEAD = {'B':'Control','C':'Code','F':'Year','G':'Continent','H':'Country','I':'Country',
        'J':'City','K':'Name','L':'Type','M':'Condition','N':'Architects','O':'Map',
        'P':'Coordinates','T':'Link','AD':'Sphere Foto','AE':'Origen','AI':'Revisión'}
INCLUDE = set(HEAD) | {'Q','R','S'}
ENABLED = {'VINCULADO', 'YES', 'SI', 'SÍ', 'OK', 'TRUE', '1'}


def text_in(part):
    return ''.join(t.text or '' for t in part.iter(S+'t'))


def worksheet(file):
    """Solo se leen las columnas de inventario y los controles necesarios."""
    if not file.is_file():
        raise ValueError(f'No se encuentra {file}. Guarda el libro con ese nombre y cierra Excel.')
    with zipfile.ZipFile(file) as z:
        sheets = ET.fromstring(z.read('xl/workbook.xml')).find(S+'sheets')
        sheet = next((s for s in sheets if s.get('name') == 'Listado Def'), None)
        if sheet is None:
            raise ValueError('Falta la hoja Listado Def.')
        relationships = ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))
        rel = next(r for r in relationships if r.get('Id') == sheet.get(RID))
        where = posixpath.normpath(posixpath.join('xl', rel.get('Target'))).lstrip('/')
        shared = []
        if 'xl/sharedStrings.xml' in z.namelist():
            shared = [text_in(x) for x in ET.fromstring(z.read('xl/sharedStrings.xml'))]
        header = False
        with z.open(where) as stream:
            for _, r in ET.iterparse(stream, events=('end',)):
                if r.tag != S+'row':
                    continue
                number = int(r.get('r'))
                v = {k:'' for k in INCLUDE}
                for c in r.findall(S+'c'):
                    k = re.sub('[0-9]+$', '', c.get('r'))
                    if k not in INCLUDE:
                        continue
                    value = c.findtext(S+'v') or ''
                    t = c.get('t')
                    if t == 's':
                        value = shared[int(value)]
                    elif t == 'inlineStr':
                        value = text_in(c)
                    if c.find(S+'f') is not None or t == 'e':
                        value = '#REVISAR_CELDA#'
                    v[k] = value.strip()
                r.clear()
                if number == 2:
                    wrong = [k for k in HEAD if v[k] != HEAD[k]]
                    if wrong:
                        raise ValueError('Revisa la plantilla Listado Def y los encabezados de ' + ', '.join(wrong) + ' en la fila 2.')
                    header = True
                elif number >= 3 and (v['K'] or v['C'] or v['O'] == 'OK'):
                    if not header:
                        raise ValueError('No se encuentra el encabezado del listado.')
                    yield number, v


def asset_exists(relative):
    # Respeta las mayúsculas de los nombres destinados a GitHub Pages incluso en Windows.
    at = ROOT
    for bit in relative.split('/'):
        if not at.is_dir() or not any(p.name == bit for p in at.iterdir()):
            return False
        at = at / bit
    return at.is_file()


def site(i, v):
    for k in ('C','F','G','H','I','J','K','L','M','N','P'):
        if not v[k] or v[k] == '#REVISAR_CELDA#':
            raise ValueError(f'Fila {i}. Falta un valor válido en {k}{i} ({HEAD[k]}).')
    if v['AI'].casefold() == 'ubicación':
        raise ValueError(f'Fila {i}. Comprueba P{i} y cambia AI{i} a Verificada tras confirmar el punto.')
    if not re.fullmatch(r'[0-9]{4}(?:\.0+)?', v['F']) or not 1800 <= int(float(v['F'])) <= 2100:
        raise ValueError(f'Fila {i}. Revisa F{i}. Año no válido.')
    year = int(float(v['F']))
    code = v['C']
    if not re.fullmatch(r'[0-9]{4}-[A-Z]{3}-[0-9]{4}', code) or code[:8] != f"{year:04d}-{v['H']}":
        raise ValueError(f'Fila {i}. El código en C debe tener el formato AAAA-PAÍS-0001 y concordar con F y H.')
    try:
        lat,lon = [float(t.strip()) for t in v['P'].split(',')]
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError()
    except ValueError:
        raise ValueError(f'Fila {i}. En P{i} usa latitud, longitud con punto decimal. Ejemplo 39.48404, -0.35346.') from None
    page = f'buildings/{code}/index.html' if v['T'].upper() in ENABLED else ''
    photo = f'buildings/{code}/images/cover.webp' if v['AD'].upper() == 'OK' else ''
    for uri, col in [(page, 'T'), (photo, 'AD')]:
        if uri and not asset_exists(uri):
            raise ValueError(f'Fila {i}. Falta {uri}. Añade el archivo o revisa {col}{i}.')
    return {'id':code,'name':v['K'],'city':v['J'],'country':v['I'],'countryCode':v['H'],
            'continent':v['G'],'coords':[lat, lon],'year':year,'architects':v['N'],
            'type':v['L'],'condition':v['M'],'hasPage':bool(page),'pageUrl':page or None,
            'media':{k:v[c].upper() in ENABLED for k,c in [('pictures','Q'),('plans','R'),('sections','S')]},
            'photo':photo,'page':page,'link':page}


def select_rows(rows):
    records, unique, positions = [], {}, {}
    base = added = ignored = 0
    for i, v in rows:
        mode = v['O'].upper()
        if mode not in ('NO','OK'):
            raise ValueError(f'Fila {i}. Elige OK o NO en O{i}.')
        if mode != 'OK':
            continue
        if v['AE'] not in ('Base','SOS Brutalism'):
            raise ValueError(f'Fila {i}. No cambies el origen de la columna AE.')
        new = v['AE'] != 'Base'
        if new and v['B'] != 'Revisado':
            ignored += 1
            continue
        data = site(i, v)
        code = data['id']
        if code in unique:
            raise ValueError(f'Código repetido {code} en las filas {unique[code]} y {i}.')
        unique[code] = i
        xy = tuple(data['coords'])
        if xy in positions:
            print(f'AVISO. Las filas {positions[xy]} y {i} tienen las mismas coordenadas.')
        positions[xy] = i
        records.append(data)
        if new:
            added += 1
        else:
            base += 1
    if not records:
        raise ValueError('La selección está vacía. Se conserva la web anterior.')
    print(f'Base: {base}   Altas de SOS: {added}   Total: {len(records)}')
    if ignored:
        print(f'AVISO. Quedan fuera {ignored} altas con Map en OK todavía sin Revisado en B.')
    return records


def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def make_home(source, version):
    """Primera ejecución: conecta la portada de la esfera. Después solo cambia la versión."""
    marker = '<!-- MBM Listado Def 1 -->'
    if marker not in source:
        if digest(source) != HOME_SHA:
            raise ValueError('La portada local difiere de la versión con esfera comprobada. No se ha reemplazado. Compara index.html con la rama main y conserva tus cambios.')
        start = source.index('  <script>\n    // FOTOS DE PORTADA:')
        end = source.index('</script><style>', start)
        external = """  <!-- MBM Listado Def 1 -->
  <script src="assets/data/buildings-data.js?v=000000000000"></script>
  <script>
    const SITES = window.MY_BRUTALIST_MAP_DATA;
    function siteText(value) {
      return String(value ?? "").replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;");
    }
    if (!Array.isArray(SITES) || !SITES.length) {
      document.querySelector('#boot span').textContent = 'The building list could not be loaded. Please reload.';
      throw new Error('Empty catalogue');
    }
  """
        source = source[:start]+external+source[end:]
        source = source.replace('these 3 labels','these labels')
        source = source.replace('["Operational","Abandoned","Renewed"]','["Operational","Abandoned","Renewed","Demolished","Unknown"]')
        source = source.replace('      return cats;', '''      if (raw.includes("demolished")) cats.push("Demolished");
      if (raw.includes("unknown")) cats.push("Unknown");
      return cats;''')
        source = source.replace('          siteConditions.length === 0 ||\n', '')
        anchor = '<a class="more" href="${site.link}" target="_blank" rel="noopener noreferrer">More info</a>'
        source = source.replace(anchor,'${site.link ? \x60'+anchor+'\x60 : ""}')
        for k in ('site.name','site.city','site.country','site.architects','site.continent','site.condition || ""','site.type || ""'):
            source = source.replace('${'+k+'}', '${siteText('+k+')}')
        source = source.replace("' · ' + site.type", "' · ' + siteText(site.type)")
        # Las imágenes de respaldo se reutilizan cuando el inventario crece.
        source = source.replace('function art(i){\nif(cache.has(i))',
            '''const patterns = new Map()
function art(i){
if (list.length > 500 && !list[i].photo && patterns.has(i%60)) return patterns.get(i%60)
if(cache.has(i))''')
        source = source.replace('cache.set(i,a)\nif(list[i].photo)', '''if(list.length>500 && !list[i].photo)patterns.set(i%60,a)
cache.set(i,a)
if(list[i].photo)''')
        source = source.replace('let end=Math.min(built+18,N)', 'let end=Math.min(built+(N>500?80:18),N)')
    html, count = re.subn(r'(<script src="assets/data/buildings-data\.js\?v=)[a-f0-9]{12}(">)',
                          lambda m:m[1]+version+m[2], source)
    if count != 1 or 'const SITES = window.MY_BRUTALIST_MAP_DATA;' not in html:
        raise ValueError('No se puede reconocer la conexión de la portada con el catálogo.')
    return html


def public_files(records, source):
    dataset = json.dumps(records, ensure_ascii=False, indent=2, allow_nan=False)
    dataset = dataset.replace('\u2028', '\\u2028').replace('\u2029', '\\u2029').replace('<', '\\u003c')
    version = digest(dataset)[:12]
    header = '// My Brutalist Map. Generado con actualizar_listado.bat.\n'
    meta = json.dumps(dict(schemaVersion=1,count=len(records),dataVersion=version))
    public = header+'window.MY_BRUTALIST_MAP_DATA = '+dataset+';\nwindow.MY_BRUTALIST_MAP_META = Object.freeze('+meta+');\n'
    return {DATA:public, INDEX:make_home(source,version)}


def replace_file(dest, contents):
    dest.parent.mkdir(parents=True, exist_ok=True)
    file = tempfile.NamedTemporaryFile(dir=dest.parent, delete=False)
    try:
        with file:
            file.write(contents)
        os.replace(file.name,dest)
    finally:
        if os.path.exists(file.name):
            os.unlink(file.name)


def write_changes(outputs):
    changes = {f:v for f,v in outputs.items() if not f.is_file() or f.read_text(encoding='utf-8-sig') != v}
    if not changes:
        print('Sin cambios. La web local ya coincide con la selección.')
        return
    local = Path(os.environ.get('LOCALAPPDATA') or Path.home())
    backup = local / 'MyBrutalistMap' / 'copias' / datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    backup.mkdir(parents=True, exist_ok=False)
    cache = {}
    for dest in outputs:
        cache[dest] = dest.read_bytes() if dest.exists() else None
        if cache[dest] is not None:
            (backup/dest.name).write_bytes(cache[dest])
    print('Copia de los archivos web anteriores en',backup)
    changed = []
    try:
        for dest, text in changes.items():
            replace_file(dest,text.encode('utf-8'))
            changed.append(dest)
    except OSError:
        for dest in reversed(changed):
            if cache[dest] is None:
                dest.unlink()
            else:
                replace_file(dest,cache[dest])
        raise
    print('Archivos actualizados:',', '.join(str(f.relative_to(ROOT)) for f in changed))


def run():
    if not INDEX.is_file():
        raise ValueError('Coloca el archivo BAT junto a index.html y el script Python dentro de tools.')
    if sys.argv[1:] not in ([],['--comprobar']):
        raise ValueError('Utiliza actualizar_listado.bat o el modo --comprobar.')
    records = select_rows(worksheet(MASTER))
    source = INDEX.read_text(encoding='utf-8-sig')
    results = public_files(records,source)
    pages = sum(r['hasPage'] for r in records)
    photos = sum(bool(r['photo']) for r in records)
    print(f'Fichas enlazadas: {pages}   Portadas: {photos}')
    if '--comprobar' in sys.argv:
        print('Comprobación correcta. No se ha escrito ningún archivo.')
        return
    write_changes(results)
    print('Web local preparada. No se ha enviado nada a GitHub.')


if __name__ == '__main__':
    try:
        run()
    except Exception as exc:
        print('ERROR:',exc)
        print('Corrige el problema antes de publicar.')
        sys.exit(1)
