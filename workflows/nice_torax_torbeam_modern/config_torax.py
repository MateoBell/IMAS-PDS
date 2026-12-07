"""TORAX config file with default inner sources activated and ECRH set to zero to be coupled with ECRH model such as TORBEAM."""
import numpy as np 
imas_uri = "imas:hdf5?path=${CASE_DIR}/input_data"

# Add gaussian anomalous ad-hoc transport in the core similar to what is used in HFPS. See Theo's paper.
def gaussian_profile(x, maximum, center, width):
    return maximum * np.exp(-((x - center) ** 2) / (2 * width**2))


def get_t_values(imas_uri):
    import imas
    import numpy as np
    with imas.DBEntry(imas_uri, 'r') as db:
        eq = db.get('equilibrium')
        # t_initial = eq.time[0]
        t_initial = eq.time[1] # Caused issue with initial plasma composition
        t_final = eq.time[-1]
    return t_initial, t_final

t_initial, t_final = get_t_values(imas_uri)

rhon = np.linspace(0, 1, 25)

# Setting a higher time resolution between 0 and 20s.
epsilon = 1e-5
fixed_dt= {0.0: 1, 10 - epsilon: 1e-1, 20.0 - epsilon: 1e-1, 30.0 - epsilon: 1}

CONFIG = {
    'profile_conditions': {
        'I_p_source': 'geometry',
        'psi_source': 'geometry',
    },
    'plasma_composition': {
        'main_ion': {'H': 1},
        "impurity": { # Dummy impurities and z_eff replaced by M3 actor 
            "species": {
                "Ne": None,
                "W": 4e-5,
            },
            "impurity_mode": "n_e_ratios_Z_eff",
        },
        "Z_eff": 1.6,
    },
    'numerics': {
        'evolve_current': True,
        'evolve_ion_heat': True,
        'evolve_electron_heat': True,
        'evolve_density': True,
    },
    'geometry': {
        'model_name': 'chease',
        'geometry_file': 'iterhybrid.mat2cols',
        'n_rho': 50,
    },
    'pedestal': {},
    'sources': {
        # Physics-based sources
        'ohmic': {},
        'fusion': {},
        'ei_exchange': {},
        'bremsstrahlung': {},
        'impurity_radiation': {
            'model_name': 'mavrin_fit',
            'radiation_multiplier': 3.0,
        },
        # Actuators
        'ecrh': {'mode': 'zero'},
    },
    'transport': {
        'core_transport_models': {
            'qlknn': {
                'model_name': 'qlknn',
                'DV_effective': False,
                'rho_max': 0.9,
            },
            'outer_patch': {
                'model_name': 'prescribed',
                'chi_e': 2.0,
                'chi_i': 2.0,
                'D_e': 0.2,
                'V_e': -0.2,
                'rho_min': 0.9,
                'rho_max': 1.0,
            },
            'inner_patch': {
                'model_name': 'prescribed',
                'chi_e': 1.5,
                'chi_i': 1.5,
                'D_e': 0.1,
                'V_e': 0.0,
                'rho_max': 0.3,
            },
        },
        'smoothing_width': 0.1,
        'chi_min': 0.05,
        'chi_max': 100,
        'D_e_min': 0.05,
    },
    'solver': {
        'solver_type': 'newton_raphson',
        'use_fixed_point': True,
        'n_fixed_point_iterations': 10,
        'use_pereverzev': True,
    },
    'time_step_calculator': {
        'calculator_type': 'fixed',
        'dt': 1.0,
        't_initial': t_initial,
        't_final': t_final,
        'exact_t_final': True,
        'allow_backtracking': True,
    },
    'neoclassical': {
        'bootstrap_current': {'model_name': 'sauter'},
    },
}
