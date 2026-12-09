"""Runs the dashboard headlessly with many filter combinations and fails if any tab shows an exception."""
import itertools
from streamlit.testing.v1 import AppTest

at = AppTest.from_file("dashboard.py", default_timeout=120).run()
assert not at.exception, at.exception
combos = [dict(), dict(State=["Odisha"]), dict(State=["Karnataka"], Product=["Crop Input Loan"]), dict(Branch=["Cuttack"]),
          dict(Product=["Emergency Microloan", "Dairy & Livestock Loan"]), dict(State=["Uttarakhand"], Branch=["Pauri"]),
          dict(State=["Chhattisgarh"], Branch=["Kanker"], Product=["JLG Micro-Enterprise Loan"])]
bad = 0
for c in combos:
    at = AppTest.from_file("dashboard.py", default_timeout=120).run()
    for ms in at.sidebar.multiselect:
        if ms.label in c:
            ms.set_value(c[ms.label])
    at.run()
    status = "OK" if not at.exception else "ERROR: " + str(at.exception[0].value)[:150]
    bad += bool(at.exception)
    print(f"{status:10} {c}")
raise SystemExit(bad)
