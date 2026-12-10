"""R5 — Type de document par source et types admis par nature d'affirmation.

Le type est déterminé par le champ `source` de documents.csv (vérifié : bdpm = RCP,
ansm_notice = notice patient). La nomenclature n'est pas un document : elle ne peut
donc pas fournir de posologie, d'indication ou d'interaction.
"""

TYPE_PAR_SOURCE = {
    "bdpm": "RCP", "anpp": "RCP", "ema": "RCP", "afmps": "RCP", "dailymed": "RCP",
    "ansm_notice": "notice", "afmps_notice": "notice",
    "afmps_dhpc": "DHPC",
    "thesaurus": "tableau_interactions",
}

TYPES_ADMIS = {
    "posologie": {"RCP", "notice"},
    "indication": {"RCP", "notice"},
    "contre_indication": {"RCP", "notice"},
    "effet": {"RCP", "notice", "DHPC"},
    "interaction": {"RCP", "tableau_interactions"},
}


def type_de(source):
    return TYPE_PAR_SOURCE.get(source, "inconnu")


def admis(source, nature):
    return type_de(source) in TYPES_ADMIS.get(nature, set())