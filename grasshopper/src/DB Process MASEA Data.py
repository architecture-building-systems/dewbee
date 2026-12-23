"""
Process moisture-related data collected from the MASEA database into properties 
that can be plugged in the "HygroMat" component to create a hygrothermal material.
_
Link to MASEA: https://www.masea-ensan.com/

    Args:
        _density: Number for the density of the material [kg/m3].
            
        _absorpt_coeff: Number for the water absorption coefficient (A) [kg/(m2h1/2)]
            
        _w_80: Number for the water content at RH=80% [kg/m3]

        _w_f: Number for the water content at free saturation [kg/m3]
             
        _sorption_w_m3m3: A list of moisture contents for the sorption isotherm [m3/m3]
            This list must have the same length as _sorption_rh.
            _
            Note that the units are in m3/m3.
        _sorption_rh: A list of relative humidities between 0 and 1 for the 
            sorption isotherm [-].
            This list must have the same length as _sorption_w_m3m3.
            
    Returns:
        _initial_w: A number for the initial water content ratio [kg/kg]
            _
            This corresponds to _w_80 converted in kg/kg
        _sorption_w: A list of moisture contents for the sorption isotherm [kg/m3]
            This list must have the same length as _sorption_rh.
        _sorption_rh: A list of relative humidities between 0 and 1 for the 
            sorption isotherm [-].
        suction_w: A list of moisture contents for the liquid suction [kg/m3]
        suction_coeff: A list of (moisture-dependent) suction coefficients for 
            the liquid suction [m2/s].
        redist_w: A list of moisture contents for the liquid redistribution [kg/m3]
        redist_coeff: A list of (moisture-dependent) redistribution coefficients 
            for the liquid redistribution [m2/s].
        
"""

DEWBEE_COMPONENT_VERSION = "0.1.2"
ghenv.Component.Name = "DB Process MASEA Data"
ghenv.Component.NickName = 'ProcessMASEA'
try:
    import dewbee
    ghenv.Component.Message = dewbee.component_message(
        DEWBEE_COMPONENT_VERSION
    )
except ImportError:
    ghenv.Component.Message = "?"
ghenv.Component.Category = 'Dewbee'
ghenv.Component.SubCategory = "1 :: Constructions"

# Import dewbee dependencies
try:
    import dewbee.utils as utils
    import dewbee.masea as masea
    reload(utils)
    reload(masea)
    from dewbee.masea import a_value_to_si, liquid_coefficients, sorption_from_masea
except Exception as e:
    raise ImportError('Failed to import dewbee:\n\t{}'.format(e))

try:  # import ladybug_rhino dependencies
    from ladybug_rhino.grasshopper import all_required_inputs
except ImportError as e:
    raise ImportError('\nFailed to import ladybug_rhino:\n\t{}'.format(e))

if all_required_inputs(ghenv.Component):
    suction_w, suction_coeff, redist_w, redist_coeff = liquid_coefficients(
        a_value_to_si(_absorpt_coeff), _w_f)
    
    initial_w = _w_80/_density
    
    # Sort by RH and add w_f(RH=100%) if not already given
    sorption_rh, sorption_w = sorption_from_masea(
        _sorption_rh, _sorption_w_m3m3, _w_f)