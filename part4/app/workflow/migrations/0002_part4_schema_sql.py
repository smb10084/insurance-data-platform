"""Part IV changes to Part III objects that Django does not manage (raw DDL kept in a migration so it is versioned).

1. sp_refresh_county_features: Part III pivoted CountyMeasure with MAX(CASE ...) over all periods. That was correct
   while each measure had one period, but once a second release arrives (CHR 2026 supplement) MAX() would pick the
   larger value, not the latest one. The procedure now takes the latest PeriodYear per county and measure.
2. Metadata correction found in Part IV: Socrata dataset i46a-9kgh, used since Part II and labelled "2024 release",
   is the PLACES 2025 release (BRFSS 2023 data). Values are unchanged; the catalog label is corrected.
3. New data source for the March 2026 County Health Rankings supplemental release used to demonstrate re-training.
"""
from django.db import migrations

FIX_PROC = """
DROP PROCEDURE IF EXISTS sp_refresh_county_features;
CREATE PROCEDURE sp_refresh_county_features()
BEGIN
  DELETE FROM mv_county_features;
  INSERT INTO mv_county_features (CountyFIPS, AsOfYear, PLACES_CHD, PLACES_DIABETES, PLACES_CANCER, PLACES_HIGHCHOL, PLACES_OBESITY,
         PLACES_COPD, PLACES_BPHIGH, PLACES_SMOKING, PLACES_BINGE, PLACES_LPA, PLACES_SLEEP, PLACES_DEPRESSION, CHR_AGE65, CHR_RURAL,
         CHR_INCOME, CHR_CHILD_POVERTY, CHR_UNINSURED, CHR_PM25, CHR_FOOD_ENV, CHR_FOOD_INSECURE, CHR_EXERCISE_ACCESS)
    SELECT m.CountyFIPS, MAX(m.PeriodYear),
           MAX(CASE WHEN m.MeasureCode='PLACES_CHD' THEN m.MeasureValue END),
           MAX(CASE WHEN m.MeasureCode='PLACES_DIABETES' THEN m.MeasureValue END),
           MAX(CASE WHEN m.MeasureCode='PLACES_CANCER' THEN m.MeasureValue END),
           MAX(CASE WHEN m.MeasureCode='PLACES_HIGHCHOL' THEN m.MeasureValue END),
           MAX(CASE WHEN m.MeasureCode='PLACES_OBESITY' THEN m.MeasureValue END),
           MAX(CASE WHEN m.MeasureCode='PLACES_COPD' THEN m.MeasureValue END),
           MAX(CASE WHEN m.MeasureCode='PLACES_BPHIGH' THEN m.MeasureValue END),
           MAX(CASE WHEN m.MeasureCode='PLACES_SMOKING' THEN m.MeasureValue END),
           MAX(CASE WHEN m.MeasureCode='PLACES_BINGE' THEN m.MeasureValue END),
           MAX(CASE WHEN m.MeasureCode='PLACES_LPA' THEN m.MeasureValue END),
           MAX(CASE WHEN m.MeasureCode='PLACES_SLEEP' THEN m.MeasureValue END),
           MAX(CASE WHEN m.MeasureCode='PLACES_DEPRESSION' THEN m.MeasureValue END),
           MAX(CASE WHEN m.MeasureCode='CHR_AGE65' THEN m.MeasureValue END),
           MAX(CASE WHEN m.MeasureCode='CHR_RURAL' THEN m.MeasureValue END),
           MAX(CASE WHEN m.MeasureCode='CHR_INCOME' THEN m.MeasureValue END),
           MAX(CASE WHEN m.MeasureCode='CHR_CHILD_POVERTY' THEN m.MeasureValue END),
           MAX(CASE WHEN m.MeasureCode='CHR_UNINSURED' THEN m.MeasureValue END),
           MAX(CASE WHEN m.MeasureCode='CHR_PM25' THEN m.MeasureValue END),
           MAX(CASE WHEN m.MeasureCode='CHR_FOOD_ENV' THEN m.MeasureValue END),
           MAX(CASE WHEN m.MeasureCode='CHR_FOOD_INSECURE' THEN m.MeasureValue END),
           MAX(CASE WHEN m.MeasureCode='CHR_EXERCISE_ACCESS' THEN m.MeasureValue END)
    FROM CountyMeasure m
    JOIN (SELECT CountyFIPS, MeasureCode, MAX(PeriodYear) AS PeriodYear FROM CountyMeasure GROUP BY CountyFIPS, MeasureCode) latest
      ON latest.CountyFIPS = m.CountyFIPS AND latest.MeasureCode = m.MeasureCode AND latest.PeriodYear = m.PeriodYear
    GROUP BY m.CountyFIPS;
END
"""

LABEL_FIX = """
UPDATE DataSource SET SourceName = 'PLACES: County Data (GIS Friendly), 2025 release (BRFSS 2023)'
 WHERE SourceCode = 'CDC_PLACES' AND AccessURL LIKE '%i46a-9kgh%'
"""
NEW_SOURCE = """
INSERT IGNORE INTO DataSource (SourceCode, SourceName, Publisher, AccessURL, License, RefreshCadence, Classification, DataSteward)
VALUES ('CHR_SUPP', 'County Health Rankings supplemental data release, March 2026',
        'University of Wisconsin Population Health Institute',
        'https://www.countyhealthrankings.org/sites/default/files/media/document/analytic_supplement_20260325%5B1%5D.csv',
        'Free use with attribution', 'ANNUAL', 'PUBLIC', 'Actuarial Data Office')
"""


def run(sql_list):
    def f(apps, schema_editor):
        with schema_editor.connection.cursor() as c:
            for s in sql_list:
                c.execute(s)
    return f


class Migration(migrations.Migration):
    dependencies = [("workflow", "0001_initial")]
    operations = [
        migrations.RunPython(run([s for s in FIX_PROC.split("CREATE PROCEDURE")[0].strip().split(";") if s.strip()] +
                                 ["CREATE PROCEDURE" + FIX_PROC.split("CREATE PROCEDURE")[1]]), migrations.RunPython.noop),
        migrations.RunPython(run([LABEL_FIX, NEW_SOURCE]), migrations.RunPython.noop),
    ]
