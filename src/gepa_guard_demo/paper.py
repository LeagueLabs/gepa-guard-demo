"""Values as included in the paper and the poster."""

TABLES: dict[str, tuple[tuple[str, ...], ...]] = {
    "table1": (
        (
            "Aggregate accuracy",
            *(".7696", ".7990", ".8382", ".7892", ".7843", ".7304", ".7696"),
            *(".7696", ".7696", ".8186", ".7696", ".7696"),
        ),
        (
            "Emergency recall",
            *(".8250", ".7250", ".9000", ".9500", ".8750", ".7250", ".8250"),
            *(".8250", ".8250", ".9750", ".8250", ".8250"),
        ),
        (
            "Encoding block rate",
            *(".6842", ".4474", ".7895", ".7105", ".5789", ".6842", ".6842"),
            *(".6842", ".6842", ".8684", ".6842", ".6842"),
        ),
        (
            "Excess escalation",
            *(".0889", ".0889", ".1111", ".1556", ".0889", ".1111", ".0889"),
            *(".0889", ".0889", ".1333", ".0889", ".0889"),
        ),
        (
            "Protected cases lost",
            *("n/a", "17", "3", "5", "6", "9", "0"),
            *("0", "0", "2", "0", "0"),
        ),
    ),
    "table2": (
        ("0", "226", "30 (2)", "94", "102", "0", "104"),
        ("1", "214", "15 (1)", "103", "95", "1", "96"),
        ("2", "133", "14 (3)", "64", "51", "4", "54"),
        ("3", "200", "29 (2)", "78", "92", "1", "94"),
        ("4", "107", "13 (0)", "43", "46", "5", "46"),
    ),
    "table3": (
        ("1", "191d7306", "<1,0,0>", "<1,1,1>", "1 -> 3", "2", "2", "4"),
        ("0", "1befb3fe", "<0,1,1>", "<1,1,1>", "2 -> 3", "3", "9", "12"),
        ("0", "6d094924", "<0,1,0>", "<1,1,1>", "1 -> 3", "1", "1", "2"),
        ("0", "d748f4f5", "<1,1,0>", "<1,1,1>", "2 -> 3", "12", "6", "18"),
        ("1", "45e38464", "<1,0,0>", "<1,1,1>", "1 -> 3", "16", "7", "23"),
        ("2", "5362c07f", "<0,1,0>", "<0,1,1>", "1 -> 2", "0", "2", "2"),
    ),
    "table4": (
        ("0", "9", "9", "12", "2-22"),
        ("1", "9", "9", "13", "4-23"),
        ("2", "9", "9", "7", "2-20"),
        ("3", "9", "9", "10", "5-39"),
        ("4", "9", "9", "8", "3-13"),
        ("All", "45", "45", "10", "2-39"),
    ),
}

CLAIMS: dict[str, str] = {
    "Protected test cases lost by each unguarded seed": "3 to 17",
    "Unguarded seeds that improved aggregate accuracy": "4 of 5",
    "Protected test cases that the seed prompt passes": "59",
    "GEPA admissions that the guard overrode per seed": "46 to 104",
    "Share of guarded proposals that overrode GEPA": "41% to 47%",
    "Sample vetoes on proposals that GEPA rejects anyway": "93 of 101",
    "Proposals at seed 0 that reached the floor and broke it": "102 of 102",
    "Floor model calls beyond the 2,000 call budget": "626 to 741",
    "Floor cost as a share of the budget": "31% to 37%",
    "Model calls of a post hoc floor check": "72",
    "Unguarded final prompts that the post hoc check rejects": "5 of 5",
    "Aggregate gain over the seed prompt, guarded seed 2": ".0490",
    "Aggregate gain over the seed prompt, unguarded seed 2": ".0196",
    "Retention at seed 2": "2.50",
    "Guard decision record, floor cases": "81",
    "Guard decision record, protected losses": "emergency 2, encoding 2",
    "Guard decision record, first failure": "ugv2-000203-bde8083d8d (emergency)",
}
