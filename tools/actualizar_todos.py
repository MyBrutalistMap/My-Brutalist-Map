#!/usr/bin/env python3
"""My Brutalist Map. Catálogo completo. Lee Listado Def sin modificar el Excel ni publicar en GitHub."""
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
S = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
RID = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'
HEAD = {'B':'Control','C':'Code','F':'Year','G':'Continent','H':'Country','I':'Country',
        'J':'City','K':'Name','L':'Type','M':'Condition','N':'Architects','O':'Map',
        'P':'Coordinates','T':'Link','AD':'Sphere Foto','AE':'Origen','AI':'Revisión'}
INCLUDE = set(HEAD) | {'Q','R','S','AF'}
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
                    if t == 'e' or (c.find(S+'f') is not None and not value):
                        value = '#REVISAR_CELDA#'
                    v[k] = value.strip()
                r.clear()
                if number == 2:
                    wrong = [k for k in HEAD if k not in ('B','O','AE','AI','AD') and v[k] != HEAD[k]]
                    if wrong:
                        raise ValueError('Revisa la plantilla Listado Def y los encabezados de ' + ', '.join(wrong) + ' en la fila 2.')
                    header = True
                elif number >= 3 and (v['K'] or v['C']):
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


def parse_year(text, row):
    if not text or text.casefold() in {'0000', '0', '?', 'unknown', 's/f', 'n/a', '-', '—'}:
        return None
    if re.fullmatch(r'[0-9]{4}(?:\.0+)?', text) and 1800 <= int(float(text)) <= 2100:
        return int(float(text))
    print(f'AVISO F{row}. Año no reconocido. Se mostrará como desconocido.')
    return None


def parse_position(raw, review, row):
    if review.casefold() in ('ubicación','ubicacion'):
        return None,'check'
    if not raw:
        return None,'missing'
    try:
        # Acepta el formato de la plantilla y pares separados por punto y coma.
        if ';' in raw:
            parts = [q.strip().replace(',','.') for q in raw.split(';')]
        else:
            parts = raw.split(',')
        lat,lon = [float(t) for t in parts]
        if (math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and
                -180 <= lon <= 180 and (lat != 0 or lon != 0)):
            return [lat,lon],'mapped'
    except ValueError:
        pass
    print(f'AVISO P{row}. Revisa la posición. Se incluye la obra sin marcador.')
    return None,'invalid'


def site(i, v):
    for k in ('C','K','G','I','H'):
        if not v[k] or v[k] == '#REVISAR_CELDA#':
            raise ValueError(f'Fila {i}. Falta un valor válido en {k}{i} ({HEAD[k]}).')
    code = v['C'].upper()
    if not re.fullmatch(r'[0-9]{4}-[A-Z]{3}-[0-9]{4}', code):
        raise ValueError(f'C{i}. El código debe tener el formato AAAA-XXX-0001. Se admite 0000 para un año pendiente.')
    year = parse_year(v['F'],i)
    if code[5:8] != v['H'].upper() or (year and code[:4] != str(year)):
        print(f'AVISO C{i}. Comprueba que el código concuerda con F y H. Se conserva el identificador de C.')
    coords,status = parse_position(v['P'],v['AI'],i)
    page = f'buildings/{code}/index.html' if v['T'].upper() in ENABLED else ''
    photo = f'buildings/{code}/images/cover.webp' if v['AD'].upper() == 'OK' else ''
    if page and not asset_exists(page):
        print(f'AVISO T{i}. No existe {page}. Se omite el enlace.')
        page = ''
    if photo and not asset_exists(photo):
        print(f'AVISO AD{i}. No existe {photo}. Se usa la ilustración.')
        photo = ''
    def known(k, default='Unknown'):
        return v[k] if v[k] and v[k]!='#REVISAR_CELDA#' else default
    sos = ''
    if v['AE'] == 'SOS Brutalism' and re.fullmatch('[0-9]{5,12}',v['AF']):
        sos = 'https://www.sosbrutalism.org/cms/'+v['AF']
    return {'id':code,'name':v['K'],'city':known('J','City unknown'),'country':v['I'],
            'countryCode':v['H'],'continent':v['G'],'coords':coords,'year':year,
            'architects':known('N'),'type':known('L'),'condition':known('M'),
            'hasPage':bool(page),'pageUrl':page or None,
            'media':{k:v[c].upper() in ENABLED for k,c in [('pictures','Q'),('plans','R'),('sections','S')]},
            'photo':photo,'page':page,'link':page,'sourceUrl':sos,'positionStatus':status}


def catalog(rows):
    records, unique, positions = [], {}, {}
    for i, v in rows:
        rec = site(i,v)
        code = rec['id']
        if code in unique:
            raise ValueError(f'Código repetido {code} en las filas {unique[code]} y {i}. Revisa la columna C.')
        unique[code] = i
        if rec['coords'] is not None:
            xy = tuple(rec['coords'])
            if xy in positions:
                print(f'AVISO. Filas {positions[xy]} y {i} con la misma posición.')
            positions[xy] = i
        records.append(rec)
    if not records:
        raise ValueError('El libro no contiene obras. Se conserva la web anterior.')
    counts = {s:sum(r['positionStatus']==s for r in records) for s in ('mapped','missing','check','invalid')}
    print(f"CATALOGO: {len(records)}    MAPA: {counts['mapped']}    SIN MARCADOR: {len(records)-counts['mapped']}")
    print(f"Sin coordenadas: {counts['missing']}   Por confirmar: {counts['check']}   No válidas: {counts['invalid']}")
    print('Obras sin año:',sum(r['year'] is None for r in records))
    return records


def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def make_home(source, version):
    if '<!-- MBM Full Catalog 2 -->' not in source:
        raise ValueError('Copia también el index.html del ZIP en la raíz del proyecto. La portada anterior no admite fichas sin coordenadas.')
    result, count = re.subn(r'(<script src="assets/data/buildings-data\.js\?v=)[a-f0-9]{12}(">)',
                             lambda m:m[1]+version+m[2], source)
    if count != 1:
        raise ValueError('No se encuentra una única referencia a assets/data/buildings-data.js en index.html.')
    return result


def public_files(records, source):
    dataset = json.dumps(records, ensure_ascii=False, indent=2, allow_nan=False)
    dataset = dataset.replace('\u2028', '\\u2028').replace('\u2029', '\\u2029').replace('<', '\\u003c')
    version = digest(dataset)[:12]
    header = '// My Brutalist Map. Generado con actualizar_web.bat.\n'
    meta = json.dumps(dict(schemaVersion=2,count=len(records),mapped=sum(r["coords"] is not None for r in records),dataVersion=version))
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
        print('Sin cambios. El catálogo local está actualizado.')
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
        raise ValueError('Utiliza actualizar_web.bat o el modo --comprobar.')
    print('Modo completo. Se incluyen las obras de Listado Def sin filtrar por B ni O.')
    records = catalog(worksheet(MASTER))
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
