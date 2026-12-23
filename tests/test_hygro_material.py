# coding=utf-8
"""Tests for HygroMaterial and the conversion of MASEA data."""
import pytest

from dewbee.hygro_material import HygroMaterial, default_metadata
from dewbee.masea import liquid_coefficients, parse_masea_xml, sorption_from_masea

OLD_DATA = {
    'type': 'HygroMaterial', 'identifier': 'Test', 'porosity': 0.2, 'initial_w': 0.03,
    'sorption_w': [0, 5, 6], 'sorption_rh': [0, 0.4, 0.8],
    'suction_w': [0, 5], 'suction_coeff': [0, 5e-9],
    'redist_w': [0, 5], 'redist_coeff': [0, 5e-10],
    'diff_rh': [0.6], 'diff_resist': [7], 'conductivity_w': [0], 'conductivity': [0.8]
}

XML = u"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE Materials PUBLIC "Materials" "http://www.masea-ensan.de/materials.dtd">
<Materials version="1.0"><Literatures>
<Literature author="Author" date="01.01.2004" publisher="" title="DIN A & B"/>
</Literatures><Material>
<Name><Text language="Deutsch">Lehm <5%</Text></Name><Institute>IBP</Institute>
<Scalar value="1514"><PhysQuantity><Symbol>\\rho</Symbol></PhysQuantity></Scalar>
<Scalar value="-1"><PhysQuantity><Symbol>u_{(f)}</Symbol></PhysQuantity></Scalar>
<Scalar value="2,8"><PhysQuantity><Symbol>W_w(1h)</Symbol></PhysQuantity></Scalar>
<Matrix><Name><Text>Feuchtespeicherfunktion</Text></Name>
<Row><Value>0.8</Value><Value>0.02</Value><Value>-1.0</Value></Row>
<Row><Value>0.5</Value><Value>0.01</Value><Value>-1.0</Value></Row>
</Matrix></Material></Materials>"""


def test_old_dictionaries_still_load():
    material = HygroMaterial.from_dict(OLD_DATA)
    assert material.metadata == default_metadata()
    assert material.scalars == {}
    assert material.info == ''


def test_descriptive_fields_are_kept_but_not_written_to_idf():
    data = dict(OLD_DATA, info='Source: X', metadata={'public': True, 'sources': ['X']},
                scalars={'mbv_ideal': 1.5})
    material = HygroMaterial.from_dict(HygroMaterial.from_dict(data).to_dict())
    assert material.info == 'Source: X'
    assert material.metadata == dict(default_metadata(), public=True, sources=['X'])
    assert material.scalars == {'mbv_ideal': 1.5}
    assert material.to_idf() == HygroMaterial.from_dict(OLD_DATA).to_idf()


def test_metadata_is_not_shared_between_materials():
    HygroMaterial.from_dict(OLD_DATA).metadata['sources'].append('X')
    assert HygroMaterial.from_dict(OLD_DATA).metadata['sources'] == []


def test_parse_masea_xml():
    record = parse_masea_xml(XML)
    assert record['name'] == 'Lehm <5%'
    assert record['literature'] == ['Author, DIN A & B, 2004']
    assert record['density'] == 1514
    assert record['w_f'] is None  # -1 is a missing value
    assert record['a_value_h'] == 2.8
    assert record['sorption'] == [(0.5, 0.01), (0.8, 0.02)]
    assert record['suction'] == []


@pytest.mark.parametrize('rh, w, expected', [
    ([0.8, 0.5], [0.02, 0.01], ([0.5, 0.8, 1], [10, 20, 300])),  # sorted, w_f added
    ([0.5, 1.0], [0.01, 0.25], ([0.5, 1.0], [10, 250])),         # already has RH = 1
    ([0.5, 0.97], [0.01, 0.31], ([0.5, 0.97], [10, 310])),       # w_f below the last point
])
def test_sorption_from_masea(rh, w, expected):
    result = sorption_from_masea(rh, w, 300)
    assert result[0] == expected[0]
    assert result[1] == pytest.approx(expected[1])


def test_liquid_coefficients():
    w, suction, redist_w, redist = liquid_coefficients(0.05, 250)
    assert w == redist_w and w[0] == 0 and w[-1] == pytest.approx(250)
    assert suction[0] == 0
    assert suction[-1] == pytest.approx(3.8 * (0.05 / 250)**2)
    assert redist[-1] == pytest.approx(suction[-1] / 10)
