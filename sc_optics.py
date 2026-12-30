"""The sights of the hand weapons in 3D, from the game files. Written by a script beside them, not by hand.

By 3D model. t: picture of the reticle, l: middle of the glass and its width and height in m, u: SightUVScale and p: SightParallax of its
material, s: size, g: glows strongly, at: look through this place, z: {item: [zoom, second zoom or 0, night vision: 1 green, 2 white]}. A weapon that comes with a sight names the item.
TARGET: the picture on the targets of the range."""
TARGET = "45d6db8b9b"
OPTICS = {
    "behr_binoculars_01": {"t": "257bca617a", "l": [0.02461, -0.00273, 0.05145, 0.03483, 0.03481], "u": 1.0, "p": 5.0, "s": 3, "z": {"behr_binoculars_01": [10.0, 0, 1], "behr_binoculars_01_tint01": [10.0, 0, 1], "behr_binoculars_01_tint02": [10.0, 0, 1], "behr_binoculars_01_tint03": [10.0, 0, 1], "behr_binoculars_01_collector01": [10.0, 0, 1]}, "at": 1},
    "behr_optics_holo_x1_s1": {"t": "705d5eb596", "l": [0.0, 0.00752, -0.01114, 0.02626, 0.02626], "u": 1.2, "p": 5.0, "s": 1, "z": {"behr_optics_holo_x1_s1": [1.0, 2.0, 0]}},
    "behr_optics_holo_x2_s1": {"t": "44baa051ba", "l": [0.00075, 0.00789, -0.01071, 0.02668, 0.02667], "u": 1.0, "p": 10.0, "s": 1, "z": {"behr_optics_holo_x2_s1": [2.0, 3.0, 0]}},
    "behr_optics_holo_x3_s1": {"t": "b15c6ac277", "l": [0.00074, 0.00739, -0.00919, 0.02669, 0.02579], "u": 1.2, "p": 5.0, "s": 1, "z": {"behr_optics_holo_x3_s1": [3.0, 4.0, 0], "behr_optics_holo_x3_s1_tint01": [3.0, 4.0, 0]}},
    "behr_optics_rdot_x1_s1": {"t": "0f4a161a4e", "l": [-0.0001, 0.00719, -0.00891, 0.02611, 0.02609], "u": 1.0, "p": 5.0, "s": 1, "z": {"behr_optics_rdot_x1_s1": [1.0, 0, 0]}},
    "behr_optics_tsco_x16_s3": {"t": "7044bc9de6", "l": [0.0, 0.00287, 0.09235, 0.03537, 0.03536], "u": 1.0, "p": 10.0, "s": 3, "z": {"behr_optics_tsco_x16_s3": [16.0, 0, 0]}},
    "behr_optics_tsco_x4_s2": {"t": "aa3883ce73", "l": [-0.0, 0.00471, 0.06021, 0.03111, 0.0311], "u": 1.0, "p": 10.0, "s": 2, "z": {"behr_optics_tsco_x4_s2": [4.0, 6.0, 0]}},
    "behr_optics_tsco_x8_s3": {"t": "552423241e", "l": [0.0, 0.00287, 0.08434, 0.03326, 0.03326], "u": 1.0, "p": 10.0, "s": 3, "z": {"behr_optics_tsco_x8_s3": [8.0, 0, 0]}},
    "behr_rifle_ballistic_01_contestedzonereward": "nvtc_optics_tsco_x4_s2_lamp",
    "behr_rifle_ballistic_01_white02_tow": "nvtc_optics_holo_x2_s1",
    "behr_smg_ballistic_01_white02_tow": "nvtc_optics_holo_x1_s1",
    "behr_sniper_ballistic_01": "behr_optics_tsco_x8_s3",
    "gmni_optics_tsco_x4_s2": {"t": "80484f6132", "l": [0.0, 0.00978, 0.07337, 0.0299, 0.03258], "u": 1.0, "p": 10.0, "s": 2, "z": {"gmni_optics_tsco_x4_s2": [4.0, 0, 0], "gmni_optics_tsco_x4_s2_firerats01": [4.0, 2.5, 0]}},
    "gmni_optics_tsco_x8_s3": {"t": "80484f6132", "l": [1e-05, 0.01107, 0.10537, 0.02981, 0.03257], "u": 1.0, "p": 10.0, "s": 3, "z": {"gmni_optics_tsco_x8_s3": [8.0, 0, 0], "gmni_optics_tsco_x8_s3_store01": [8.0, 0, 0], "gmni_optics_tsco_x8_s3_firerats01": [8.0, 4.0, 0]}},
    "gmni_smg_ballistic_01_contestedzonereward": "nvtc_optics_holo_x1_s1_lamp",
    "gmni_sniper_ballistic_01": "gmni_optics_tsco_x8_s3",
    "hdgw_optics_tsco_x4_s2": {"t": "db4f0e094c", "l": [0.0, 0.00522, 0.07596, 0.02502, 0.02503], "u": 1.0, "p": 2.0, "s": 2, "z": {"hdgw_optics_tsco_x4_s2": [4.0, 1.5, 0]}},
    "klwe_optics_disp_x8_s3": {"t": "cee5711b22", "l": [0.00201, 0.00101, 0.09664, 0.03479, 0.02707], "u": 1.0, "p": 3.0, "s": 3, "z": {"klwe_optics_disp_x8_s3": [8.0, 0, 0]}},
    "klwe_optics_holo_x1_5_s1": {"t": "a6bd75f8ab", "l": [0.0, 0.01255, -0.00437, 0.02897, 0.02568], "u": 1.0, "p": 3.0, "s": 1, "z": {"klwe_optics_holo_x1_5_s1": [1.5, 3.0, 0]}},
    "klwe_optics_holo_x2_s1": {"t": "c0b997a329", "l": [0.0, 0.01332, -0.00417, 0.03513, 0.02215], "u": 1.0, "p": 3.0, "s": 1, "z": {"klwe_optics_holo_x2_s1": [2.0, 4.0, 0]}},
    "klwe_optics_holo_x3_s1": {"t": "5c7e959b18", "l": [0.0, 0.01692, -0.00437, 0.02897, 0.02564], "u": 1.0, "p": 3.0, "s": 1, "z": {"klwe_optics_holo_x3_s1": [3.0, 0, 2]}},
    "klwe_optics_rdot_x1_s1": {"t": "263fdb5299", "l": [-1e-05, 0.01092, -0.02661, 0.04183, 0.04034], "u": 1.0, "p": 3.0, "s": 1, "z": {"klwe_optics_rdot_x1_s1": [1.0, 3.0, 0]}},
    "klwe_optics_tsco_2_5x_s2": {"t": "e66965506a", "l": [0.00171, 0.00498, 0.05084, 0.03684, 0.02897], "u": 1.0, "p": 3.0, "s": 2, "z": {"klwe_optics_tsco_2_5x_s2": [2.0, 5.0, 0]}},
    "klwe_optics_tsco_3_5x_s2": {"t": "a4f4956361", "l": [0.0, 0.00285, 0.06483, 0.04057, 0.03088], "u": 1.0, "p": 3.0, "s": 2, "z": {"klwe_optics_tsco_3_5x_s2": [3.0, 5.5, 0]}},
    "klwe_sniper_energy_01": "klwe_optics_disp_x8_s3",
    "ksar_optics_tsco_x8_s3": {"t": "a4bb334961", "l": [-0.0, 0.00203, 0.12616, 0.03711, 0.03712], "u": 1.0, "p": 10.0, "s": 3, "z": {"ksar_optics_tsco_x8_s3": [8.0, 0, 0]}},
    "ksar_pistol_ballistic_01_spc": "nvtc_optics_holo_x1_s1_lamp",
    "ksar_rifle_energy_01_blue_gold_contestedzonereward": "nvtc_optics_holo_x2_s1_lamp",
    "ksar_smg_energy_01_contestedzonereward": "nvtc_optics_holo_x1_s1_lamp",
    "ksar_sniper_ballistic_01": "ksar_optics_tsco_x8_s3",
    "lbco_optics_tsco_x16_s3": {"t": "0ad36e96d5", "l": [0.00142, 0.00079, 0.10014, 0.04088, 0.04089], "u": 1.0, "p": 10.0, "s": 3, "z": {"lbco_optics_tsco_x16_s3": [16.0, 0, 0], "lbco_optics_tsco_x16_s3_imp01": [16.0, 0, 0], "lbco_optics_tsco_x16_s3_acid01": [16.0, 0, 0], "lbco_optics_tsco_x16_s3_sunset01": [16.0, 0, 0], "lbco_optics_tsco_x16_s3_chromic01": [16.0, 0, 0]}, "g": 1},
    "lbco_sniper_energy_01": "lbco_optics_tsco_x16_s3",
    "nvtc_optics_holo_x1_s1": {"t": "de55b3cdf0", "l": [-0.0, 0.00846, -0.01386, 0.02752, 0.01957], "u": 1.25, "p": 5.0, "s": 1, "z": {"nvtc_optics_holo_x1_s1": [1.0, 0, 0], "nvtc_optics_holo_x1_s1_lamp": [1.0, 0, 1], "nvtc_optics_holo_x1_s1_tint01": [1.0, 0, 0]}},
    "nvtc_optics_holo_x2_s1": {"t": "56f1879afb", "l": [-0.0, 0.00848, -0.01352, 0.02752, 0.0195], "u": 1.25, "p": 5.0, "s": 1, "z": {"nvtc_optics_holo_x2_s1": [2.0, 3.0, 0], "nvtc_optics_holo_x2_s1_lamp": [2.0, 0, 1]}},
    "nvtc_optics_holo_x3_s1": {"t": "961313368f", "l": [-0.0, 0.00648, -0.00885, 0.02941, 0.02339], "u": 1.25, "p": 5.0, "s": 1, "z": {"nvtc_optics_holo_x3_s1": [3.0, 0, 0], "nvtc_optics_holo_x3_s1_lamp": [3.0, 0, 1], "nvtc_optics_holo_x3_s1_tint01": [3.0, 0, 0]}},
    "nvtc_optics_rdot_x1_s1": {"t": "0c6ddb1073", "l": [-0.0, 0.00612, -0.01633, 0.03041, 0.02702], "u": 1.2, "p": 5.0, "s": 1, "z": {"nvtc_optics_rdot_x1_s1": [1.0, 0, 0], "nvtc_optics_rdot_x1_s1_lamp": [1.0, 0, 1], "nvtc_optics_rdot_x1_s1_firerats01": [1.0, 3.0, 0]}, "g": 1},
    "nvtc_optics_tsco_x4_s2": {"t": "2b1fa86e81", "l": [1e-05, 0.01102, 0.06484, 0.04126, 0.02668], "u": 1.0, "p": 3.5, "s": 2, "z": {"nvtc_optics_tsco_x4_s2": [4.0, 0, 0], "nvtc_optics_tsco_x4_s2_lamp": [4.0, 0, 1], "nvtc_optics_tsco_x4_s2_firerats01": [4.0, 2.0, 0]}},
    "nvtc_optics_tsco_x8_s3": {"t": "5535b2cacb", "l": [0.0, 0.01062, 0.09213, 0.04234, 0.02907], "u": 1.0, "p": 10.0, "s": 3, "z": {"nvtc_optics_tsco_x8_s3": [6.0, 10.0, 0], "nvtc_optics_tsco_x8_s3_lamp": [6.0, 0, 1]}},
    "volt_optics_holo_x1_s1": {"t": "c9725a36f1", "l": [-1e-05, 0.00942, -0.00147, 0.05052, 0.04286], "u": 1.0, "p": 1.5, "s": 1, "z": {"volt_optics_holo_x1_s1": [1.0, 0, 0]}},
    "volt_optics_holo_x2_s1": {"t": "daa00e3468", "l": [-1e-05, 0.00942, -0.00279, 0.05052, 0.04286], "u": 1.0, "p": 1.5, "s": 1, "z": {"volt_optics_holo_x2_s1": [2.0, 0, 0]}},
    "volt_optics_holo_x3_s1": {"t": "1888d27780", "l": [-2e-05, 0.00858, -0.00317, 0.05098, 0.04282], "u": 1.0, "p": 1.5, "s": 1, "z": {"volt_optics_holo_x3_s1": [3.0, 0, 0]}},
    "volt_optics_tsco_x8_s3": {"t": "804b89e4fc", "l": [-0.0026, 0.0039, 0.07678, 0.04549, 0.04467], "u": 1.7, "p": 1.0, "s": 3, "z": {"volt_optics_tsco_x8_s3": [4.0, 8.0, 0], "volt_optics_tsco_x8_s3_tint01": [4.0, 8.0, 0], "volt_optics_tsco_x8_s3_tint02": [4.0, 8.0, 0], "volt_optics_tsco_x8_s3_tint03": [4.0, 8.0, 0], "volt_optics_tsco_x8_s3_store01": [4.0, 8.0, 0], "volt_optics_tsco_x8_s3_collector01": [4.0, 8.0, 0]}},
    "volt_rifle_energy_01_collector01": "volt_optics_holo_x1_s1",
    "volt_rifle_energy_01_collector02": "volt_optics_holo_x1_s1",
    "volt_smg_energy_01_collector01": "volt_optics_holo_x1_s1",
    "volt_smg_energy_01_tint01_optic_001": "behr_optics_holo_x3_s1_tint01",
    "volt_smg_energy_01_tint02_optic_001": "nvtc_optics_holo_x1_s1_tint01",
    "volt_smg_energy_01_tint03_optic_001": "nvtc_optics_holo_x3_s1_tint01",
    "volt_sniper_energy_01": "volt_optics_tsco_x8_s3",
}


def pictures(model):
    """The pictures a model with a sight needs besides its own textures."""
    o = OPTICS.get(model)
    if isinstance(o, str):
        o = next((x for x in OPTICS.values() if isinstance(x, dict) and o in x["z"]), None)
    return {o["t"], TARGET} if o else set()
