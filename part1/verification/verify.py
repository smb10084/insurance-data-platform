"""Executable verification of the Project Support Material cases (slides 6-9) against the v2 insurance EDM.
Builds the schema in SQLite with foreign keys enforced, loads each case as data, queries it,
and runs negative tests that the model's keys/constraints must reject."""
import sqlite3, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DDL = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "DDL", "insurance_edm_sqlite.sql")
RES = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "verification_results.json")
db = sqlite3.connect(":memory:")
db.execute("PRAGMA foreign_keys = ON")
db.executescript(open(DDL).read())
def ins(t, rows):
    for r in rows:
        db.execute(f"INSERT INTO {t} VALUES ({','.join('?' * len(r))})", r)

# ---------------- reference data ----------------
ins("Company", [("COL", "Columbus Life & Accident Co.", "01"), ("NYC", "Columbus Life & Accident Co. of New York", "02")])
ins("Associate", [
    (1, "Hale", "Gerald", "1960-02-11", "NPN1001", "ACTIVE", None, "1990-01-01"),
    (2, "Price", "David", "1965-03-12", "NPN1002", "ACTIVE", None, "1995-01-01"),
    (3, "Kent", "Rob", "1970-04-13", "NPN1003", "ACTIVE", None, "2000-01-01"),
    (4, "Ward", "Cliff", "1972-05-14", "NPN1004", "ACTIVE", None, "2003-01-01"),
    (5, "Brooks", "Keith", "1985-06-15", "NPN1005", "ACTIVE", None, "2015-01-01"),
    (6, "Lowe", "Jim", "1971-07-16", "NPN1006", "ACTIVE", None, "2002-01-01"),
    (7, "Ford", "Ken", "1968-08-17", "NPN1007", "ACTIVE", None, "1999-01-01"),
    (8, "Dunn", "Pat", "1966-09-18", "NPN1008", "ACTIVE", None, "1997-01-01"),
    (9, "Stone", "John", "1980-01-01", "NPN1009", "ACTIVE", None, "2010-01-01"),
    (10, "Ruiz", "Luis", "1982-01-01", "NPN1010", "ACTIVE", None, "2012-01-01"),
    (11, "Shah", "Adi", "1988-01-01", "NPN1011", "ACTIVE", None, "2018-01-01"),
    (12, "Carter", "Walt", "1950-01-01", "NPN1012", "DECEASED", "2025-03-02", "1980-01-01"),
    (13, "Moore", "Dave", "1952-01-01", "NPN1013", "DECEASED", "2026-01-20", "1982-01-01"),
    (14, "Bell", "Bob", "1975-01-01", "NPN1014", "ACTIVE", None, "2008-01-01")])
ins("SalesHierarchy", [
    (1, "TERRITORY", "Southeast", None, None, 1, "2010-01-01", None),
    (2, "STATEOP", "Georgia", 1, "GA", 2, "2010-01-01", None),
    (3, "DIVISION", "North Georgia", 2, "GA", None, "2010-01-01", None),
    (4, "REGION", "Atlanta", 3, "GA", 3, "2010-01-01", None),
    (5, "DISTRICT", "Atlanta Metro", 4, "GA", 4, "2010-01-01", None),
    (6, "STATEOP", "Alabama", 1, "AL", 8, "2010-01-01", None),
    (7, "DIVISION", "North Alabama", 6, "AL", None, "2010-01-01", None),
    (8, "REGION", "Birmingham", 7, "AL", 7, "2010-01-01", None),
    (9, "DISTRICT", "Birmingham Metro", 8, "AL", 6, "2010-01-01", None)])
wn = [(1, "W-GA-1001", "GA"), (2, "W-GA-1002", "GA"), (3, "W-GA-1003", "GA"), (4, "W-GA-1004", "GA"), (5, "W-GA-1005", "GA"),
      (5, "W-AL-2005", "AL"), (6, "W-AL-2004", "AL"), (7, "W-AL-2003", "AL"), (8, "W-AL-2002", "AL"),
      (9, "W-GA-1009", "GA"), (10, "W-GA-1010", "GA"), (11, "W-GA-1011", "GA"), (12, "W-GA-1012", "GA"), (13, "W-GA-1013", "GA"), (14, "W-GA-1014", "GA")]
ins("WritingNumber", [("COL", w, a, s, f"LIC-{s}-{a:04d}", "2015-01-01", None) for a, w, s in wn])
C = "COL"
ins("ManagerContract", [
    (C, "W-GA-1001", "0", "TD", None, None, None, 1, "2010-01-01", "TD1"),
    (C, "W-GA-1002", "0", "SSC", C, "W-GA-1001", "0", 2, "2010-01-01", "SS1"),
    (C, "W-GA-1003", "0", "RSC", C, "W-GA-1002", "0", 4, "2010-01-01", "RS1"),
    (C, "W-GA-1004", "0", "DSC", C, "W-GA-1003", "0", 5, "2010-01-01", "DS1"),
    (C, "W-GA-1005", "0", "AS", C, "W-GA-1004", "0", 5, "2015-01-01", "AS1"),
    (C, "W-AL-2002", "0", "SSC", C, "W-GA-1001", "0", 6, "2010-01-01", "SS1"),
    (C, "W-AL-2003", "0", "RSC", C, "W-AL-2002", "0", 8, "2010-01-01", "RS1"),
    (C, "W-AL-2004", "0", "DSC", C, "W-AL-2003", "0", 9, "2010-01-01", "DS1"),
    (C, "W-AL-2005", "A", "AS", C, "W-AL-2004", "0", 9, "2024-02-01", "AS1"),
    (C, "W-GA-1009", "0", "AS", C, "W-GA-1004", "0", 5, "2010-01-01", "AS1"),
    (C, "W-GA-1010", "0", "AS", C, "W-GA-1004", "0", 5, "2012-01-01", "AS1"),
    (C, "W-GA-1011", "0", "AS", C, "W-GA-1004", "0", 5, "2018-01-01", "AS1"),
    (C, "W-GA-1012", "0", "AS", C, "W-GA-1004", "0", 5, "1980-01-01", "AS1"),
    (C, "W-GA-1013", "0", "AS", C, "W-GA-1004", "0", 5, "1982-01-01", "AS1"),
    (C, "W-GA-1014", "0", "AS", C, "W-GA-1004", "0", 5, "2008-01-01", "BRK")])
ins("AssocRelation", [(5, 4, "RECRUITED_BY", "2015-01-01", None), (14, 10, "BROKER_FOR", "2020-01-01", None)])

# ---------------- accounts ----------------
A = lambda i, co, n, a1, city, st, z: (i, co, n, None, a1, None, city, st, z, f"58-{i:07d}", f"G{i:05d}", 50, "ACTIVE", "2015-01-01", "2026-01-01", "HIGH", None, None)
ins("Account", [
    A(1, "COL", "Walmart Stores - Columbus", "3101 Main St", "Columbus", "GA", "31901"),
    A(2, "COL", "Keith's Garage", "12 Oak St", "Columbus", "GA", "31904"),
    A(3, "COL", "Cliff's Garage", "40 Pine St", "Columbus", "GA", "31906"),
    A(4, "COL", "Scott's Dry Cleaners", "77 Elm St", "Columbus", "GA", "31907"),
    A(5, "COL", "Archdiocese of Orlando", "50 E Robinson St", "Orlando", "FL", "32801"),
    A(6, "COL", "St. Jude's Church", "100 Church Rd", "Orlando", "FL", "32803"),
    A(7, "COL", "St. Mary's Church", "200 Mary Ln", "Orlando", "FL", "32804"),
    A(8, "COL", "Pepsi Co.", "700 Anderson Hill Rd", "Purchase", "NY", "10577"),
    A(9, "COL", "Gary's Trucking Co.", "9 Freight Way", "Columbus", "GA", "31909"),
    A(10, "COL", "Gene's Auto Parts", "15 Route 9", "Edison", "NJ", "08817"),
    A(12, "COL", "XYZ Corp.", "123 Main St.", "Albany", "NY", "12345"),
    A(13, "NYC", "XYZ Corp.", "123 Main St.", "Albany", "NY", "12345"),
    A(14, "COL", "Dana's Dry Cleaning", "5 Bay St", "Columbus", "GA", "31901"),
    A(15, "COL", "Scott's Garage", "88 Lake Dr", "Columbus", "GA", "31907")])
ins("AccountRelation", [(6, 5, "GM_MASTER", "2018-01-01", None), (7, 5, "GM_MASTER", "2018-01-01", None),
                        (6, 8, "FLEX_MASTER", "2020-01-01", None), (6, 7, "PARTICIPANT", "2018-01-01", None)])
ins("AccountAlias", [
    ("GM_COL", "C-55102", 10, "GENES AUTO PARTS", "15 RT 9", "EDISON", "NJ", "08817", "TAXID", "CONFIRMED"),
    ("GM_NY", "N-08841", 10, "Gene's Auto Parts Inc", "15 Route 9", "Edison", "NJ", "08817", "NAME_ADDR", "CONFIRMED"),
    ("FLEX", "F-02290", 10, "Genes Auto Parts", "15 Rte 9 Ste A", "Edison", "NJ", "08817", "TAXID", "CONFIRMED"),
    ("GM_COL", "C-55187", 10, "GENE'S AUTO PARTS", "15 ROUTE 9", "EDISON", "NJ", "08817", "DUPLICATE", "PENDING")])
ins("BillingAccount", [(1, "Walmart Columbus - FSA", "PO Box 1001", "Columbus", "GA", "31902", "MONTHLY", 1),
                       (2, "Walmart Columbus - Life", "PO Box 1002", "Columbus", "GA", "31902", "MONTHLY", 1),
                       (3, "Walmart Columbus - A&H", "PO Box 1003", "Columbus", "GA", "31902", "MONTHLY", 1),
                       (4, "Keith's Garage", "12 Oak St", "Columbus", "GA", "31904", "MONTHLY", 0)])
rows = []
for lob, b in (("FSA", 1), ("LIFE", 2), ("AH", 3)):
    for cls in ("SALARIED", "HOURLY"):
        rows.append((1, b, lob, cls, "2024-01-01", None))
for acct in (2, 3, 4):
    for lob in ("LIFE", "AH"):
        rows.append((acct, 4, lob, "ALL", "2023-01-01", None))
ins("Account_BillingAccount", rows)
ins("AccountAdmin", [(1, "Torres", "Maria", "706-555-0101", "mtorres@example.com", "FSA"),
                     (2, "Nguyen", "Paul", "706-555-0102", None, "LIFE"), (3, "Okafor", "Ruth", "706-555-0103", None, "AH")])
ins("Acct_AcctAdmin", [(1, 1, "FSA", "2024-01-01", None), (1, 2, "LIFE", "2024-01-01", None), (1, 3, "AH", "2024-01-01", None),
                       (2, 1, "FSA", "2025-01-01", None), (14, 1, "FSA", "2025-06-01", None)])

# ---------------- customers ----------------
P = lambda i, l, f, dob, g: (i, "PERSON", l, f, None, None, dob, None, g, f"tok_{i:04d}", "SSN", None, "EN", f"L{i}")
ins("Customer", [P(1, "Lee", "Shannon", "1988-04-02", "M"), P(2, "Miller", "Keith", "1990-06-10", "M"), P(3, "Miller", "Anna", "1991-09-21", "F"),
                 P(4, "Miller", "Ben", "2026-02-14", "M"), P(5, "Miller", "Bella", "2026-02-14", "F"),
                 P(6, "Warbucks", "Oliver", "1940-12-25", "M"), P(7, "Warbucks", "James", "1972-05-05", "M"), P(8, "Warbucks", "Grace", "1974-07-07", "F"),
                 P(9, "Warbucks", "Lily", "2005-03-03", "F"),
                 (10, "TRUST", None, None, None, None, None, "Warbucks Family Trust", None, "tok_0010", "TIN", None, None, "L10"),
                 P(11, "Carter", "Helen", "1952-02-02", "F"), P(12, "Carter", "Tom", "1978-08-08", "M"), P(13, "Ortiz", "Sam", "1993-11-11", "M")])
ins("CustomerRelation", [(6, 7, "PARENT_OF", "1972-05-05", None), (6, 10, "GRANTOR_OF", "2010-01-01", None), (7, 8, "SPOUSE", "2000-06-01", None),
                         (7, 9, "PARENT_OF", "2005-03-03", None), (2, 3, "SPOUSE", "2025-05-01", None), (2, 4, "PARENT_OF", "2026-02-14", None),
                         (2, 5, "PARENT_OF", "2026-02-14", None), (11, 12, "PARENT_OF", "1978-08-08", None)])
ins("Account_Member", [(9, 1, "2019-03-01", "2024-05-31", "PRIMARY", "HOURLY"), (2, 1, "2024-06-01", "2025-10-31", "PRIMARY", "HOURLY"),
                       (9, 1, "2025-01-15", "2025-10-31", "SECONDARY", "HOURLY"), (9, 1, "2025-11-01", None, "PRIMARY", "HOURLY"),
                       (2, 13, "2022-01-01", None, "PRIMARY", "HOURLY"), (14, 2, "2022-03-01", None, "PRIMARY", "SALARIED"),
                       (15, 2, "2025-04-01", None, "SECONDARY", "HOURLY")])
ins("CommissionBeneficiary", [(12, 11, "2025-03-02", 50, "BEQUEST"), (12, 12, "2025-03-02", 50, "BEQUEST"), (13, 12, "2026-01-20", 100, "BEQUEST")])
ins("Account_Associate", [(1, C, "W-GA-1009", "0", "ORIG_SERV", "2015-01-01", None, "2019-06-01"),
                          (1, C, "W-GA-1010", "0", "SERVICING", "2019-07-01", None, "2026-10-15"),
                          (1, C, "W-GA-1011", "0", "ASSISTING", "2024-01-01", None, "2026-10-15"),
                          (1, C, "W-GA-1014", "0", "BROKER", "2015-01-01", None, None),
                          (2, C, "W-GA-1005", "0", "SERVICING", "2016-01-01", None, "2026-09-01"),
                          (14, C, "W-GA-1005", "0", "SERVICING", "2022-03-01", None, "2026-08-12")])

# ---------------- ratebook & contracts ----------------
ins("ProductPlan", [("AH", "ACCIDENT", "ACC-BASE", "BASE", "Accident base plan", "R100"), ("AH", "ACCIDENT", "SPOUSE-RIDER", "RIDER", "Spouse coverage rider", "R101"),
                    ("AH", "ACCIDENT", "CHILD-RIDER", "RIDER", "Children coverage rider", "R102"), ("AH", "HEALTH", "HOSP-BASE", "BASE", "Hospital/health base", "R200"),
                    ("AH", "HEALTH", "DREAD-DISEASE", "RIDER", "Dread disease rider", "R201"), ("LIFE", "TERM", "TERM20", "BASE", "20-year term life", "R300")])
ins("Contract", [
    ("K-1001", "AH", "ACCIDENT", "ACC-BASE", None, "2024-03-01", "2024-03-15", "INFORCE", "DIRECT", "tok_bank_77", None),
    ("H-2001", "AH", "HEALTH", "HOSP-BASE", None, "2023-01-05", "2023-02-01", "INFORCE", "BANKDRAFT", "tok_bank_91", None),
    ("L-2002", "LIFE", "TERM", "TERM20", None, "2020-05-01", "2020-06-01", "INFORCE", "DIRECT", "tok_card_12", None),
    ("A-2003", "AH", "ACCIDENT", "ACC-BASE", None, "2022-04-01", "2022-04-20", "INFORCE", "DIRECT", "tok_card_31", None),
    ("P-3001", "AH", "ACCIDENT", "ACC-BASE", 9, "2020-08-01", "2020-08-15", "INFORCE", "PAYROLL", None, None),
    ("S-4001", "AH", "ACCIDENT", "ACC-BASE", None, "2026-03-01", "2026-03-10", "INFORCE", "DIRECT", "tok_card_44", None)])
ins("ContractBenefit", [
    ("K-1001", 1, "AH", "ACCIDENT", "ACC-BASE", C, "W-GA-1009", "0", "2024-03-15", "ACTIVE"),       # Year 1 - John
    ("K-1001", 2, "AH", "ACCIDENT", "SPOUSE-RIDER", C, "W-GA-1010", "0", "2025-05-20", "ACTIVE"),   # Year 2 - Luis
    ("K-1001", 3, "AH", "ACCIDENT", "CHILD-RIDER", C, "W-GA-1011", "0", "2026-03-01", "ACTIVE"),    # Year 3 - Adi
    ("H-2001", 1, "AH", "HEALTH", "HOSP-BASE", C, "W-GA-1012", "0", "2023-02-01", "ACTIVE"),
    ("H-2001", 2, "AH", "HEALTH", "DREAD-DISEASE", C, "W-GA-1012", "0", "2023-02-01", "ACTIVE"),
    ("L-2002", 1, "LIFE", "TERM", "TERM20", C, "W-GA-1013", "0", "2020-06-01", "ACTIVE"),
    ("A-2003", 1, "AH", "ACCIDENT", "ACC-BASE", C, "W-GA-1013", "0", "2022-04-20", "ACTIVE"),
    ("P-3001", 1, "AH", "ACCIDENT", "ACC-BASE", C, "W-GA-1005", "0", "2020-08-15", "ACTIVE"),
    ("S-4001", 1, "AH", "ACCIDENT", "ACC-BASE", C, "W-AL-2005", "A", "2026-03-10", "ACTIVE")])
ins("ContractPremium", [
    ("K-1001", 1, "P01", 32.50, "MONTHLY", "2024-03-15", "2025-03-14"), ("K-1001", 1, "P02", 34.10, "MONTHLY", "2025-03-15", None),
    ("K-1001", 2, "P01", 18.00, "MONTHLY", "2025-05-20", None),
    ("K-1001", 3, "P01", 9.00, "MONTHLY", "2026-03-01", None), ("K-1001", 3, "P02", 9.00, "MONTHLY", "2026-03-01", None),
    ("H-2001", 1, "P01", 410.00, "MONTHLY", "2023-02-01", None), ("H-2001", 2, "P01", 45.00, "MONTHLY", "2023-02-01", None),
    ("L-2002", 1, "P01", 61.00, "MONTHLY", "2020-06-01", None), ("A-2003", 1, "P01", 52.00, "MONTHLY", "2022-04-20", None),
    ("P-3001", 1, "P01", 12.75, "WEEKLY", "2020-08-15", None), ("S-4001", 1, "P01", 60.00, "MONTHLY", "2026-03-10", None)])
ins("ContractingPartyInRole", [
    ("K-1001", 2, "OWNER", "2024-03-15", None), ("K-1001", 2, "PAYER", "2024-03-15", None), ("K-1001", 2, "INSURED", "2024-03-15", None),
    ("H-2001", 6, "OWNER", "2023-02-01", None), ("H-2001", 10, "PAYER", "2023-02-01", None),
    ("L-2002", 6, "OWNER", "2020-06-01", None), ("L-2002", 6, "PAYER", "2020-06-01", None), ("L-2002", 6, "INSURED", "2020-06-01", None),
    ("A-2003", 7, "OWNER", "2022-04-20", None), ("A-2003", 7, "PAYER", "2022-04-20", None), ("A-2003", 7, "INSURED", "2022-04-20", None),
    ("P-3001", 1, "OWNER", "2020-08-15", None), ("P-3001", 1, "PAYER", "2020-08-15", None), ("P-3001", 1, "INSURED", "2020-08-15", None),
    ("S-4001", 13, "OWNER", "2026-03-10", None), ("S-4001", 13, "PAYER", "2026-03-10", None), ("S-4001", 13, "INSURED", "2026-03-10", None)])
ins("BenefitForBenefitingParty", [
    ("K-1001", 1, 2, "COVERED", "2024-03-15"), ("K-1001", 2, 3, "COVERED", "2025-05-20"), ("K-1001", 3, 4, "COVERED", "2026-03-01"), ("K-1001", 3, 5, "COVERED", "2026-03-01"),
    ("H-2001", 1, 7, "COVERED", "2023-02-01"), ("H-2001", 1, 8, "COVERED", "2023-02-01"), ("H-2001", 1, 9, "COVERED", "2023-02-01"), ("H-2001", 2, 7, "COVERED", "2023-02-01"),
    ("L-2002", 1, 6, "COVERED", "2020-06-01"), ("L-2002", 1, 7, "BENEFICIARY", "2020-06-01"),
    ("A-2003", 1, 7, "COVERED", "2022-04-20"), ("A-2003", 1, 8, "COVERED", "2022-04-20"), ("A-2003", 1, 9, "COVERED", "2022-04-20"),
    ("P-3001", 1, 1, "COVERED", "2020-08-15"), ("S-4001", 1, 13, "COVERED", "2026-03-10")])
pm = [("K-1001", 1, "P01", "W-GA-1009"), ("K-1001", 1, "P02", "W-GA-1009"), ("K-1001", 2, "P01", "W-GA-1010"), ("K-1001", 3, "P01", "W-GA-1011"),
      ("K-1001", 3, "P02", "W-GA-1011"), ("H-2001", 1, "P01", "W-GA-1012"), ("H-2001", 2, "P01", "W-GA-1012"), ("L-2002", 1, "P01", "W-GA-1013"),
      ("A-2003", 1, "P01", "W-GA-1013"), ("P-3001", 1, "P01", "W-GA-1005")]
ins("Premium_MgmtContract", [(c, b, p, C, w, "0", 20, 100, None) for c, b, p, w in pm] + [("S-4001", 1, "P01", C, "W-AL-2005", "A", 20, 100, None)])
pc_unit = {"W-GA-1009": (9, 5), "W-GA-1010": (10, 5), "W-GA-1011": (11, 5), "W-GA-1012": (12, 5), "W-GA-1013": (13, 5), "W-GA-1005": (5, 5)}
ins("ProductionCredit", [(c, b, p, pc_unit[w][0], pc_unit[w][1], 100) for c, b, p, w in pm] + [("S-4001", 1, "P01", 5, 5, 100)])
db.commit()

# ---------------- cases (slides 6-9) ----------------
CASES = [
 dict(id="A1", slide="Slide 6 - Account", rel="Account (n..n) BillingAccount",
      text="WalMart, Columbus uses 3 PO boxes for FSA, Life and A&H invoices, for salaried / hourly employees.",
      support="Account_BillingAccount resolves the M:N. Its key includes LineOfBusiness and EmployeeClass, so each (LOB, class) pair routes to its own PO box.",
      verdict="Amended (A3)", sql="SELECT a.AccountName, ab.LineOfBusiness, ab.EmployeeClass, b.BillingAddress1 AS bill_to FROM Account_BillingAccount ab JOIN Account a USING (AccountID) JOIN BillingAccount b USING (BillingAccountID) WHERE a.AccountID=1 ORDER BY ab.LineOfBusiness, ab.EmployeeClass"),
 dict(id="A2", slide="Slide 6 - Account", rel="Account (n..n) BillingAccount",
      text="Keith's Garage uses 1 address for all company business. Cliff's Garage and Scott's Dry Cleaners pay Keith's Garage a fee to do their company paperwork.",
      support="One BillingAccount (Keith's Garage) is linked to three Accounts: the 'many' side runs in both directions.",
      verdict="Supported", sql="SELECT b.BAcctName AS billing_account, GROUP_CONCAT(DISTINCT a.AccountName) AS accounts_billed, COUNT(DISTINCT a.AccountID) AS n_accounts FROM Account_BillingAccount ab JOIN Account a USING (AccountID) JOIN BillingAccount b USING (BillingAccountID) WHERE b.BillingAccountID=4 GROUP BY b.BAcctName"),
 dict(id="A3", slide="Slide 6 - Account", rel="Account (n..n) Account",
      text="The Archdiocese of Orlando has St. Jude's and St. Mary's Churches as members and fellow participants. St. Jude's uses the Archdiocese as its GroupMaster master and Pepsi Co. as its Flex master.",
      support="AccountRelation (recursive M:N) with RelationshipType GM_MASTER, FLEX_MASTER, PARTICIPANT - one account can have different masters per system.",
      verdict="Supported", sql="SELECT m.AccountName AS account, ar.RelationshipType, r.AccountName AS related_account FROM AccountRelation ar JOIN Account m ON m.AccountID=ar.AccountID JOIN Account r ON r.AccountID=ar.RelatedAccountID ORDER BY m.AccountName, ar.RelationshipType"),
 dict(id="A4", slide="Slide 6 - Account", rel="Account (n..n) AccountAdmin",
      text="WalMart, Columbus uses 3 administrators for FSA, Life and A&H invoices. A particular administrator is an FSA expert and services multiple accounts.",
      support="Acct_AcctAdmin resolves the M:N with AdminRole in the key.",
      verdict="Supported", sql="SELECT ad.AdminFirstName||' '||ad.AdminLastName AS admin, ad.Specialty, a.AccountName, x.AdminRole FROM Acct_AcctAdmin x JOIN AccountAdmin ad USING (AdminID) JOIN Account a USING (AccountID) ORDER BY ad.AdminID, a.AccountName"),
 dict(id="A5", slide="Slide 6 - Account", rel="Account (1..n) AccountMember",
      text="Keith's Garage has multiple employees. Shannon worked at Gary's Trucking (where he bought his policy), joined Keith's Garage, moonlighted at Gary's, then quit Keith's Garage and returned to Gary's, retaining his original policy. Records are kept 13 months.",
      support="Account 1..n Account_Member lists every employee of Keith's Garage. Account_Member has StartDate in its key and an EndDate, so every stint is kept; EmploymentType marks moonlighting. The policy belongs to the Customer (with the payroll Account as a non-identifying FK), so it survives job changes. The ended stint stays in the TDS for 13 months after its EndDate.",
      verdict="Supported", sql="SELECT c.CustFirstName||' '||c.CustLastName AS employee, a.AccountName, m.EmploymentType, m.StartDate, COALESCE(m.EndDate,'current') AS EndDate, CASE WHEN m.EndDate IS NULL THEN 'active' WHEN date(m.EndDate,'+13 months') >= '2026-11-09' THEN 'retain in TDS' ELSE 'archive to DW' END AS retention_2026_11_09, COALESCE((SELECT GROUP_CONCAT(ContractNumber) FROM ContractingPartyInRole x WHERE x.CustomerID=m.CustomerID AND x.ContractingRole='OWNER'),'-') AS policies_owned FROM Account_Member m JOIN Account a USING (AccountID) JOIN Customer c USING (CustomerID) WHERE m.CustomerID=1 OR m.AccountID=2 ORDER BY c.CustomerID, m.StartDate"),
 dict(id="A6", slide="Slide 6 - Account", rel="AccountAlias",
      text="Gene's Auto Parts (NJ) has GroupMaster Columbus info for Life, GroupMaster New York info for A&H and Flex info for FSA; a duplicate GroupMaster Columbus entry is also found. After consolidation: one Account and 3 + 1 alias records for review in APB.",
      support="AccountAlias (weak, keyed by AliasSource + AliasID) keeps every original record unchanged, with the survival-tree rule and the APB review status.",
      verdict="Supported (A8 adds MatchRule/ReviewStatus)", sql="SELECT a.AccountID, a.AccountName, x.AliasSource, x.AliasID, x.AliasName, x.MatchRule, x.ReviewStatus FROM AccountAlias x JOIN Account a USING (AccountID) ORDER BY x.AliasSource, x.AliasID"),
 dict(id="A7", slide="Slide 6 - Account", rel="Account (CompanyCode in the logical key)",
      text="Two XYZ Corp.'s at 123 Main St., Albany, NY 12345 are legitimate if one is a Columbus-based and one a NY-based group, but NOT if both are Columbus-based (or both NY-based).",
      support="Alternate key UNIQUE(CompanyCode, AccountName, LocationAddress1, LocationCity, LocationState, LocationZip). The legitimate pair loads; the illegitimate one is rejected (negative test N1).",
      verdict="Supported (enforced by AK)", sql="SELECT AccountID, CompanyCode, AccountName, LocationAddress1||', '||LocationCity||', '||LocationState||' '||LocationZip AS location FROM Account WHERE AccountName='XYZ Corp.'"),
 dict(id="S1", slide="Slide 7 - Associate", rel="Account (n..n) ManagerContract",
      text="One associate, using a particular SitCode of a writing number, sells to and services many accounts. One account can have an Original Servicing Associate, Servicing Associate, Assisting Associate, Broker, etc.",
      support="Account_Associate resolves Account M:N ManagerContract with AssociateRole in the key.",
      verdict="Supported", sql="SELECT a.AccountName, aa.AssociateRole, s.AssocFirstName AS associate, aa.WritingNumber||'/'||aa.SitCode AS sitcode FROM Account_Associate aa JOIN Account a USING (AccountID) JOIN WritingNumber w ON w.CompanyCode=aa.CompanyCode AND w.WritingNumber=aa.WritingNumber JOIN Associate s ON s.AssociateID=w.AssociateID ORDER BY a.AccountName, aa.AssociateRole"),
 dict(id="S2", slide="Slide 7 - Associate", rel="Associate (1..n) ManagerContract",
      text="Keith has many writing numbers (state licenses) and many SitCodes. SitCode0 is his formal chain Cliff/Rob/David/Gerald (DSC/RSC/SSC/TD, Georgia). His side deal with Jim in Alabama creates SitCodeA with uplines Jim/Ken/Pat/Gerald.",
      support="Associate 1..n WritingNumber 1..n ManagerContract (weak). ManagerContract's recursive upline FK lets a recursive query walk each chain.",
      verdict="Supported", sql="WITH RECURSIVE chain(start, depth, cc, wn, sc, lvl) AS (SELECT m.WritingNumber||'/'||m.SitCode, 0, m.ParentCompanyCode, m.ParentWritingNumber, m.ParentSitCode, m.Level FROM ManagerContract m JOIN WritingNumber w USING (CompanyCode, WritingNumber) WHERE w.AssociateID=5 UNION ALL SELECT c.start, c.depth+1, m.ParentCompanyCode, m.ParentWritingNumber, m.ParentSitCode, m.Level FROM chain c JOIN ManagerContract m ON m.CompanyCode=c.cc AND m.WritingNumber=c.wn AND m.SitCode=c.sc) SELECT c.start AS keith_sitcode, w.LicenseState AS state, GROUP_CONCAT(s.AssocFirstName||' ('||m.Level||')', ' > ') AS upline_chain FROM chain c JOIN ManagerContract m ON m.CompanyCode=c.cc AND m.WritingNumber=c.wn AND m.SitCode=c.sc JOIN WritingNumber w2 ON w2.CompanyCode=m.CompanyCode AND w2.WritingNumber=m.WritingNumber JOIN Associate s ON s.AssociateID=w2.AssociateID JOIN WritingNumber w ON w.WritingNumber=substr(c.start,1,instr(c.start,'/')-1) GROUP BY c.start ORDER BY c.start"),
 dict(id="S3", slide="Slide 7 - Associate", rel="Commissions vs. Production Credit",
      text="Every contract premium is accounted for twice: commissions follow the writing associate's SitCode chain; production credit (contests) follows the writing associate's geographical hierarchy.",
      support="Premium_MgmtContract links the premium to the writing SitCode (commission chain via uplines). ProductionCredit links the same premium to the associate's home district, which rolls up through SalesHierarchy. Keith's Alabama sale (policy S-4001 via SitCodeA) pays commissions up the Alabama chain but scores production in Georgia.",
      verdict="Supported", sql="WITH RECURSIVE up(cc,wn,sc,lvl,n) AS (SELECT pm.CompanyCode, pm.WritingNumber, pm.SitCode, 'writer', 0 FROM Premium_MgmtContract pm WHERE pm.ContractNumber='S-4001' UNION ALL SELECT m.ParentCompanyCode, m.ParentWritingNumber, m.ParentSitCode, m.Level, up.n+1 FROM up JOIN ManagerContract m ON m.CompanyCode=up.cc AND m.WritingNumber=up.wn AND m.SitCode=up.sc WHERE m.ParentSitCode IS NOT NULL), geo(id,n) AS (SELECT HierUnitID, 0 FROM ProductionCredit WHERE ContractNumber='S-4001' UNION ALL SELECT h.ParentUnitID, geo.n+1 FROM geo JOIN SalesHierarchy h ON h.HierUnitID=geo.id WHERE h.ParentUnitID IS NOT NULL) SELECT 'COMMISSION (SitCode chain)' AS accounting, GROUP_CONCAT(s.AssocFirstName||'@'||w.LicenseState, ' > ') AS path FROM (SELECT * FROM up ORDER BY n) u JOIN WritingNumber w ON w.CompanyCode=u.cc AND w.WritingNumber=u.wn JOIN Associate s ON s.AssociateID=w.AssociateID UNION ALL SELECT 'PRODUCTION CREDIT (geography)', GROUP_CONCAT(h.UnitName||' ['||h.UnitLevel||']', ' > ') FROM (SELECT * FROM geo ORDER BY n) g JOIN SalesHierarchy h ON h.HierUnitID=g.id"),
 dict(id="S4", slide="Slide 7 - Associate", rel="Associate (n..n) Associate",
      text="Associate - Broker; Associate - Recruiter.",
      support="AssocRelation (recursive M:N) with RelationType.",
      verdict="Supported", sql="SELECT a.AssocFirstName AS associate, r.RelationType, b.AssocFirstName AS related_associate, r.RelationTypeDate FROM AssocRelation r JOIN Associate a ON a.AssociateID=r.AssociateID JOIN Associate b ON b.AssociateID=r.RelatedAssociateID"),
 dict(id="K1", slide="Slide 8 - Contract", rel="Contract (1..n, 1..n) ContractPremium",
      text="Year 1: John sells Keith, a bachelor, a policy. Year 2: Luis takes over John's area; Keith marries and Luis adds his wife. Year 3: Adi takes over; Keith has twins and Adi adds the children. One contract has multiple benefits and each benefit has multiple premiums.",
      support="Contract 1..n ContractBenefit (weak, BenefitSeq) 1..n ContractPremium (weak). Each benefit records the SitCode that sold it, and Premium_MgmtContract credits each premium to its own writer, so John keeps credit for the base benefit.",
      verdict="Amended (A5)", sql="SELECT cb.BenefitSeq, cb.AddedDate, cb.PlanName, s.AssocFirstName AS sold_by, cp.PremiumCode, cp.ModalPremium, COALESCE(cp.EndDate,'active') AS premium_end, (SELECT GROUP_CONCAT(c.CustFirstName) FROM BenefitForBenefitingParty b JOIN Customer c USING (CustomerID) WHERE b.ContractNumber=cb.ContractNumber AND b.BenefitSeq=cb.BenefitSeq) AS covers FROM ContractBenefit cb JOIN ContractPremium cp USING (ContractNumber, BenefitSeq) JOIN WritingNumber w ON w.CompanyCode=cb.WritingCompanyCode AND w.WritingNumber=cb.WritingNumber JOIN Associate s ON s.AssociateID=w.AssociateID WHERE cb.ContractNumber='K-1001' ORDER BY cb.BenefitSeq, cp.PremiumCode"),
 dict(id="U1", slide="Slide 9 - Customer", rel="Customer (n..n) Customer",
      text="Daddy Warbucks gets a health policy for his son and family. He sets up his trust fund to fund the policy. He also gets the dread disease rider, for his son only.",
      support="CustomerRelation (recursive M:N): parent of son, grantor of trust, son's spouse and child. The trust is itself a Customer of PartyType TRUST.",
      verdict="Amended (A1, A2)", sql="SELECT COALESCE(a.CustFirstName||' '||a.CustLastName, a.PartyName) AS party, r.RelationToCustomer, COALESCE(b.CustFirstName||' '||b.CustLastName, b.PartyName) AS related_party, b.PartyType FROM CustomerRelation r JOIN Customer a ON a.CustomerID=r.CustomerID JOIN Customer b ON b.CustomerID=r.RelatedCustomerID WHERE a.CustLastName='Warbucks' ORDER BY a.CustomerID"),
 dict(id="U2", slide="Slide 9 - Customer", rel="Customer (n..n) Contract",
      text="Daddy Warbucks is the owner of the health policy; his trust is the payer. Daddy also has a life policy for himself.",
      support="ContractingPartyInRole resolves Customer M:N Contract with role OWNER / PAYER / INSURED.",
      verdict="Amended (A2 - a trust has no DOB, so the name+DOB key could not hold it)", sql="SELECT cp.ContractNumber, c.PlanName, cp.ContractingRole, COALESCE(u.CustFirstName||' '||u.CustLastName, u.PartyName) AS party, u.PartyType FROM ContractingPartyInRole cp JOIN Contract c USING (ContractNumber) JOIN Customer u USING (CustomerID) WHERE cp.ContractNumber IN ('H-2001','L-2002') ORDER BY cp.ContractNumber, cp.ContractingRole"),
 dict(id="U3", slide="Slide 9 - Customer", rel="Customer (n..n) ContractBenefit",
      text="The son and family are the beneficiaries (covered parties) of Daddy's health policy; the dread disease rider covers the son only. The son also carries accident insurance for himself and his family.",
      support="BenefitForBenefitingParty resolves Customer M:N ContractBenefit, so coverage is defined per benefit (base vs. rider), independently of who owns or pays.",
      verdict="Supported", sql="SELECT b.ContractNumber, cb.PlanName AS benefit, GROUP_CONCAT(c.CustFirstName, ', ') AS covered_parties, (SELECT COALESCE(o.CustFirstName, o.PartyName) FROM ContractingPartyInRole x JOIN Customer o USING (CustomerID) WHERE x.ContractNumber=b.ContractNumber AND x.ContractingRole='OWNER') AS owner FROM BenefitForBenefitingParty b JOIN ContractBenefit cb USING (ContractNumber, BenefitSeq) JOIN Customer c USING (CustomerID) WHERE b.PartyRole='COVERED' AND b.ContractNumber IN ('H-2001','A-2003') GROUP BY b.ContractNumber, b.BenefitSeq"),
 dict(id="U4", slide="Slide 9 - Customer", rel="Customer (n..n) Account",
      text="Dana's Dry Cleaning has many employees, including Keith. Keith can work at Dana's Dry Cleaning and moonlight at Scott's Garage.",
      support="Account_Member resolves Customer M:N Account (same structure as case A5).",
      verdict="Supported", sql="SELECT c.CustFirstName||' '||c.CustLastName AS customer, a.AccountName, m.EmploymentType, m.StartDate FROM Account_Member m JOIN Customer c USING (CustomerID) JOIN Account a USING (AccountID) WHERE m.CustomerID=2"),
 dict(id="U5", slide="Slide 9 - Customer", rel="Customer (n..n) Associate",
      text="Walt, a long-standing associate, dies and bequeaths his commissions to his wife and son. Dave, another associate and family friend, also dies and bequeaths his commissions to Walt's son.",
      support="NEW associative entity CommissionBeneficiary (Associate M:N Customer, SharePct). The blueprint had no relationship between Customer and Associate.",
      verdict="Amended (A4)", sql="SELECT s.AssocFirstName||' '||s.AssocLastName AS associate, s.AssocStatus, c.CustFirstName||' '||c.CustLastName AS heir, cb.SharePct, cb.StartDate FROM CommissionBeneficiary cb JOIN Associate s USING (AssociateID) JOIN Customer c USING (CustomerID) ORDER BY s.AssociateID, c.CustomerID"),
]

NEG = [
 dict(id="N1", rule="Two Columbus-based XYZ Corp.'s at the same address (case A7)", sql="INSERT INTO Account VALUES (99,'COL','XYZ Corp.',NULL,'123 Main St.',NULL,'Albany','NY','12345',NULL,NULL,NULL,'ACTIVE',NULL,NULL,NULL,NULL,NULL)"),
 dict(id="N2", rule="A person customer must have a name and DOB; only trusts/orgs may omit them (A2)", sql="INSERT INTO Customer VALUES (99,'PERSON','Doe','Jane',NULL,NULL,NULL,NULL,'F',NULL,NULL,NULL,NULL,NULL)"),
 dict(id="N3", rule="Billing routing only for valid lines of business (A3)", sql="INSERT INTO Account_BillingAccount VALUES (1,1,'AUTO','ALL','2026-01-01',NULL)"),
 dict(id="N4", rule="A SitCode's upline must be an existing SitCode (S2)", sql="INSERT INTO ManagerContract VALUES ('COL','W-GA-1005','B','AS','COL','W-XX-9999','0',5,'2026-01-01',NULL)"),
 dict(id="N5", rule="The same legacy record cannot be aliased twice (A6)", sql="INSERT INTO AccountAlias VALUES ('GM_NY','N-08841',12,'X',NULL,NULL,NULL,NULL,'NAME_ADDR','PENDING')"),
 dict(id="N6", rule="Only OWNER / PAYER / INSURED are contracting roles (U2)", sql="INSERT INTO ContractingPartyInRole VALUES ('H-2001',7,'BROKER','2026-01-01',NULL)"),
 dict(id="N7", rule="A premium can only belong to an existing benefit (K1)", sql="INSERT INTO ContractPremium VALUES ('K-1001',9,'P01',5,'MONTHLY','2026-01-01',NULL)"),
]
RULES = [
 ("Commission beneficiary shares total 100% per associate", "SELECT AssociateID FROM CommissionBeneficiary GROUP BY AssociateID, StartDate HAVING SUM(SharePct)<>100"),
 ("Production-credit splits total 100% per premium", "SELECT ContractNumber FROM ProductionCredit GROUP BY ContractNumber, BenefitSeq, PremiumCode HAVING SUM(ProductionCreditSplitPercentage)<>100"),
 ("Commission splits total 100% per premium", "SELECT ContractNumber FROM Premium_MgmtContract GROUP BY ContractNumber, BenefitSeq, PremiumCode HAVING SUM(CommissionSplitPct)<>100"),
 ("Every contract has exactly one OWNER", "SELECT ContractNumber FROM Contract WHERE ContractNumber NOT IN (SELECT ContractNumber FROM ContractingPartyInRole WHERE ContractingRole='OWNER' GROUP BY ContractNumber HAVING COUNT(*)=1)"),
 ("No benefit is added before its contract was issued", "SELECT cb.ContractNumber FROM ContractBenefit cb JOIN Contract c USING (ContractNumber) WHERE cb.AddedDate < c.IssueDate"),
 ("Every premium is commissioned and credited for production", "SELECT ContractNumber FROM ContractPremium cp WHERE NOT EXISTS (SELECT 1 FROM Premium_MgmtContract pm WHERE pm.ContractNumber=cp.ContractNumber AND pm.BenefitSeq=cp.BenefitSeq AND pm.PremiumCode=cp.PremiumCode) OR NOT EXISTS (SELECT 1 FROM ProductionCredit pc WHERE pc.ContractNumber=cp.ContractNumber AND pc.BenefitSeq=cp.BenefitSeq AND pc.PremiumCode=cp.PremiumCode)"),
 ("A SitCode chain never loops back on itself", "WITH RECURSIVE ch(cc,wn,sc,root,n) AS (SELECT ParentCompanyCode,ParentWritingNumber,ParentSitCode,CompanyCode||WritingNumber||SitCode,1 FROM ManagerContract WHERE ParentSitCode IS NOT NULL UNION ALL SELECT m.ParentCompanyCode,m.ParentWritingNumber,m.ParentSitCode,ch.root,ch.n+1 FROM ch JOIN ManagerContract m ON m.CompanyCode=ch.cc AND m.WritingNumber=ch.wn AND m.SitCode=ch.sc WHERE m.ParentSitCode IS NOT NULL AND ch.n<20) SELECT root FROM ch WHERE cc||wn||sc=root"),
]

res = dict(cases=[], neg=[], rules=[])
for c in CASES:
    cur = db.execute(c["sql"]); cols = [d[0] for d in cur.description]; rows = [list(r) for r in cur.fetchall()]
    assert rows, c["id"]
    res["cases"].append(dict(c, cols=cols, rows=rows))
for n in NEG:
    try:
        db.execute(n["sql"]); out, ok = "ACCEPTED - model gap!", False
    except sqlite3.IntegrityError as ex:
        out, ok = f"Rejected: {ex}", True
    res["neg"].append(dict(n, outcome=out, ok=ok))
for name, sql in RULES:
    res["rules"].append(dict(rule=name, sql=sql, violations=len(db.execute(sql).fetchall())))
res["fk_violations"] = len(db.execute("PRAGMA foreign_key_check").fetchall())
res["table_counts"] = {t: db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for (t,) in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
json.dump(res, open(RES, "w"), indent=1, default=str)

for c in res["cases"]:
    print(f"\n[{c['id']}] {c['rel']}\n  " + " | ".join(c["cols"]))
    for r in c["rows"]: print("  " + " | ".join(str(x) for x in r))
for n in res["neg"]: print(n["id"], "OK" if n["ok"] else "FAIL", n["outcome"])
for r in res["rules"]: print("RULE", r["rule"], "->", r["violations"])
print("FK violations:", res["fk_violations"], "| rows:", sum(res["table_counts"].values()), "| tables:", len(res["table_counts"]))
