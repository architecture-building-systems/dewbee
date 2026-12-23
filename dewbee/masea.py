# coding=utf-8
"""Convert MASEA data into the inputs of a HygroMaterial.

MASEA: https://www.masea-ensan.de/
"""
import re
import xml.etree.ElementTree as ElementTree

from .utils import moisture_grid, suction

MASEA_URL = 'https://www.masea-ensan.de'

# Scalar symbols used in the XML. MASEA uses -1 and -2 for missing values.
SCALAR_KEYS = {
    r'\rho': 'density',             # kg/m3
    'c_P': 'specific_heat',         # J/kgK
    r'\lambda_r': 'conductivity',   # W/mK
    r'\mu': 'diff_resist_dry',      # -
    'u_{(80)}': 'w_80',             # kg/m3
    'u_{(f)}': 'w_f',               # kg/m3
    r'\Phi': 'porosity_percent',    # vol-%
}

# Table names in the XML, matched by how they start
TABLE_KEYS = (
    (u'Feuchtespeicherfunktion', 'sorption'),                               # -, m3/m3
    (u'Fl\xfcssigkeitstransportkoeffizienten, saugen', 'suction'),          # kg/m3, m2/s
    (u'Fl\xfcssigkeitstransportkoeffizienten, weiter', 'redistribution'),   # kg/m3, m2/s
    (u'Wasserdampfdiffusionswiderstandszahl', 'diffusion'),                 # -, -
    (u'W\xe4rmeleitf\xe4higkeit, feuchte', 'conductivity_table'),           # kg/m3, W/mK
)


def _number(text):
    """Return a non-negative float, or None for missing values."""
    try:
        value = float(str(text).strip().replace(',', '.'))
    except ValueError:
        return None
    return value if value >= 0 else None


def _text(element, path):
    return (element.findtext(path) or '').strip()


def _parse_xml(text):
    """Parse a MASEA XML string, including records with unescaped characters."""
    text = re.sub(r'<!DOCTYPE[^>]*>', '', text)
    text = re.sub(r'<\?xml.*?\?>', '', text, flags=re.S).strip()
    text = re.sub(r'&(?!#?\w+;)', '&amp;', text)
    text = re.sub(r'<(?![/!?A-Za-z])', '&lt;', text)
    # IronPython can only parse non-ASCII characters as character references
    return ElementTree.fromstring(text.encode('ascii', 'xmlcharrefreplace'))


def parse_masea_xml(text):
    """Read a MASEA XML record without changing any value or unit.

    Args:
        text: The XML string of a single material.

    Returns:
        A dictionary with the name, manufacturer, institute, categories,
        literature, scalars (see SCALAR_KEYS, plus a_value_h in kg/m2h0.5), and
        tables (see TABLE_KEYS) as lists of (x, y) sorted by x. Missing scalars
        are None, and missing tables are empty lists.
    """
    root = _parse_xml(text)
    material = root.find('Material')
    record = {
        'name': _text(material, 'Name/Text'),
        'manufacturer': _text(material, 'Manufacturer'),
        'institute': _text(material, 'Institute'),
        'categories': [_text(c, 'Text') for c in material.findall('Category')],
        'literature': [],
        'a_value_h': None
    }
    for item in root.iter('Literature'):
        parts = [item.get(k, '').strip() for k in ('author', 'title', 'publisher')]
        year = item.get('date', '').strip()[-4:]
        reference = ', '.join([p for p in parts + [year] if p])
        if reference and reference not in record['literature']:
            record['literature'].append(reference)

    for key in SCALAR_KEYS.values():
        record[key] = None
    for scalar in material.findall('Scalar'):
        symbol = _text(scalar, 'PhysQuantity/Symbol')
        key = 'a_value_h' if symbol.startswith('W_w') else SCALAR_KEYS.get(symbol)
        if key and record[key] is None:
            record[key] = _number(scalar.get('value'))

    for _, key in TABLE_KEYS:
        record[key] = []
    for table in material.findall('Matrix'):
        name = _text(table, 'Name/Text')
        for start, key in TABLE_KEYS:
            if name.startswith(start):
                points = []
                for row in table.findall('Row'):
                    values = [_number(v.text) for v in row.findall('Value')[:2]]
                    if len(values) == 2 and None not in values:
                        points.append(tuple(values))
                record[key] = sorted(set(points))
    return record


def sorption_from_masea(sorption_rh, sorption_w_m3m3, w_f=None):
    """Convert a MASEA sorption isotherm into (rh, w in kg/m3), sorted by RH.

    Free saturation (w_f, kg/m3) is added at RH = 1 when the isotherm ends before.
    """
    points = sorted(zip(sorption_rh, sorption_w_m3m3))
    rh = [p[0] for p in points]
    w = [p[1] * 1000 for p in points]
    if w_f and rh[-1] != 1 and w_f > w[-1]:
        rh.append(1)
        w.append(w_f)
    return rh, w


def a_value_to_si(a_value_h):
    """Convert the water absorption coefficient from kg/m2h0.5 to kg/m2s0.5."""
    return a_value_h / 60.0


def liquid_coefficients(a_value, w_f, n_steps=10):
    """Estimate liquid transport coefficients based on Kuenzel (1995).

    Redistribution is assumed to be 10 times lower than suction.

    Args:
        a_value: Water absorption coefficient [kg/m2s0.5].
        w_f: Free water saturation [kg/m3].
        n_steps: Number of intervals between 0 and w_f.

    Returns:
        suction_w [kg/m3], suction_coeff [m2/s], redist_w [kg/m3],
        redist_coeff [m2/s]
    """
    w = moisture_grid(w_f, n_steps)
    coeff = [suction(a_value, w_f, value) for value in w]
    return w, coeff, list(w), [value / 10 for value in coeff]
