#!/usr/bin/env python3
"""
TORAX actor wrapper for nice_torax_torbeam workflows (TORAX 2.0 / PDS-1.2.0).
- Captures incoming NICE equilibrium via receive_ids_data and preserves 2D
  equilibrium fields (profiles_2d, ggd, vacuum_toroidal_field) for TORBEAM.
- Sanitizes and loads plasma_composition from input core_profiles IDS (with
  fallback to imas_uri in python_config_module when waveform_editor omits ions).
- Delegates geometry building and profile_conditions/psi_source handling to
  TORAX-MUSCLE3's native TORAX 2.0 implementation.
"""

import importlib.util
import logging

import imas
import numpy as np
import torax_muscle3.torax_actor as ta
from torax._src import constants

logger = logging.getLogger(__name__)

orig_receive_ids_data = ta.ToraxMuscleRunner.receive_ids_data
orig_get_equilibrium_ids = ta.ToraxMuscleRunner.get_equilibrium_ids


def patched_receive_ids_data(self, ids_name: str, port_name: str):
    """Capture incoming equilibrium IDS (including 2D/GGD fields) for TORBEAM."""
    ids_data = orig_receive_ids_data(self, ids_name, port_name)
    if ids_name == "equilibrium" and ids_data is not None:
        self.received_equilibrium = ids_data[0]
    return ids_data


def patched_receive_core_profiles(self, port_name: str) -> None:
    """Receive core_profiles IDS, ensuring sanitized plasma_composition extraction
    while preserving TORAX 2.0 config-owned profile_conditions (I_p_source, psi_source)."""
    ids_data = self.receive_ids_data("core_profiles", port_name)
    if ids_data is None:
        return
    core_profiles_data, _ = ids_data

    if port_name in ("in_f", "f_init", "core_profiles_in_f"):
        cp_for_ions = core_profiles_data
        has_ions = (
            len(core_profiles_data.profiles_1d) > 0
            and hasattr(core_profiles_data.profiles_1d[0], "ion")
            and len(core_profiles_data.profiles_1d[0].ion) > 0
        )
        if not has_ions:
            # Upstream components like waveform_editor do not forward nested ion AoS.
            # Fall back to loading core_profiles from imas_uri in python_config_module.
            try:
                cfg_path = getattr(self.settings, "python_config_module", None)
                if cfg_path:
                    spec = importlib.util.spec_from_file_location(
                        "torax_user_cfg", cfg_path
                    )
                    if spec and spec.loader:
                        mod = importlib.util.module_from_spec(spec)
                        spec.loader.exec_module(mod)
                        if hasattr(mod, "imas_uri"):
                            with ta.DBEntry(mod.imas_uri, "r") as db:
                                cp_for_ions = db.get("core_profiles")
                                has_ions = (
                                    len(cp_for_ions.profiles_1d) > 0
                                    and len(cp_for_ions.profiles_1d[0].ion) > 0
                                )
            except Exception as e:
                logger.warning("Fallback load of core_profiles for ions failed: %s", e)

        if has_ions:
            # Construct cp_sliced starting at t >= 3.0s where all ions are defined
            cp_sliced = imas.IDSFactory().core_profiles()
            valid_symbols = set(constants.ION_PROPERTIES_DICT.keys())
            for i in range(len(cp_for_ions.profiles_1d)):
                s = cp_for_ions.profiles_1d[i]
                if float(s.time) < 3.0:
                    continue
                for ion in s.ion:
                    raw_name = (
                        str(ion.name).strip()
                        if hasattr(ion, "name") and ion.name.has_value
                        else ""
                    )
                    cleaned_name = raw_name.split()[0] if raw_name else ""
                    if len(cleaned_name) > 2:
                        cleaned_name = cleaned_name[:2]
                    ion.name = cleaned_name if cleaned_name in valid_symbols else ""
                cp_sliced.profiles_1d.append(s)

            if len(cp_sliced.profiles_1d) > 0:
                try:
                    plasma_composition = ta.plasma_composition_from_IMAS(
                        cp_sliced, main_ions_symbols=["H"]
                    )
                    self.torax_config.update_fields(
                        {"plasma_composition": plasma_composition}
                    )
                    logger.info(
                        "Updated plasma_composition from core_profiles IDS (t >= 3.0 s)"
                    )
                except Exception as e:
                    logger.warning(
                        "Failed to update plasma_composition from IMAS: %s", e
                    )

    if len(core_profiles_data.profiles_1d) == 1:
        core_profiles_data.profiles_1d[0].time = 0.0
    core_profiles_conditions = ta.profile_conditions_from_IMAS(core_profiles_data)
    skipped = set(ta.CONFIG_OWNED_PROFILE_CONDITIONS)
    if self.torax_config.profile_conditions.psi_source != "profile_conditions":
        skipped.add("psi")
    self.torax_config.update_fields(
        {
            f"profile_conditions.{key}": value
            for key, value in core_profiles_conditions.items()
            if key not in skipped
        }
    )
    self.runtime_params_provider = ta.RuntimeParamsProvider.from_config(
        self.torax_config
    )


def patched_get_equilibrium_ids(self):
    """Attach NICE 2D equilibrium (profiles_2d/ggd) and vacuum_toroidal_field for TORBEAM."""
    eq = orig_get_equilibrium_ids(self)
    if hasattr(self, "received_equilibrium") and self.received_equilibrium is not None:
        eq_times = np.asarray(self.received_equilibrium.time)
        time_slice_idx = int(np.argmin(np.abs(float(self.t_cur) - eq_times)))
        src_slice = self.received_equilibrium.time_slice[time_slice_idx]
        if len(src_slice.profiles_2d) > 0:
            eq.time_slice[0].profiles_2d = src_slice.profiles_2d
        if len(src_slice.ggd) > 0:
            eq.time_slice[0].ggd = src_slice.ggd
        eq.time_slice[0].profiles_1d = src_slice.profiles_1d
        eq.time_slice[0].global_quantities = src_slice.global_quantities

        if len(src_slice.profiles_1d.psi) > 0:
            psi_0 = float(src_slice.profiles_1d.psi[0])
            psi_end = float(src_slice.profiles_1d.psi[-1])
            if hasattr(eq.time_slice[0].global_quantities, "psi_axis"):
                eq.time_slice[0].global_quantities.psi_axis = psi_0
            if hasattr(eq.time_slice[0].global_quantities, "psi_magnetic_axis"):
                eq.time_slice[0].global_quantities.psi_magnetic_axis = psi_0
            eq.time_slice[0].global_quantities.psi_boundary = psi_end

        if (
            hasattr(self.received_equilibrium, "vacuum_toroidal_field")
            and self.received_equilibrium.vacuum_toroidal_field.b0.has_value
        ):
            eq.vacuum_toroidal_field.r0 = float(
                self.received_equilibrium.vacuum_toroidal_field.r0
            )
            b0_arr = self.received_equilibrium.vacuum_toroidal_field.b0
            b0_val = (
                float(b0_arr[time_slice_idx])
                if time_slice_idx < len(b0_arr)
                else float(b0_arr[0])
            )
            eq.vacuum_toroidal_field.b0 = np.array([b0_val])
    return eq


ta.ToraxMuscleRunner.receive_ids_data = patched_receive_ids_data
ta.ToraxMuscleRunner.get_equilibrium_ids = patched_get_equilibrium_ids
ta.ToraxMuscleRunner.receive_core_profiles = patched_receive_core_profiles

if __name__ == "__main__":
    ta.main()
