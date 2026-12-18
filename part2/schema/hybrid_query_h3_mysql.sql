-- H3 (MySQL 8 dialect): quote -> rate factor -> model -> gold training asset -> public sources. Verified on Azure Database for MySQL 8.0.46.
SELECT q.QuoteID, COALESCE(c.CustFirstName,'(prospect)') AS customer, CONCAT(g.CountyName,', ',g.StateCode) AS county,
       q.BaseModalPremium AS base, ra.Factor, q.QuotedModalPremium AS quoted, CONCAT(mv.ModelName,' v',mv.Version) AS model, ra.ApprovedBy,
       (SELECT GROUP_CONCAT(DISTINCT ds.SourceCode) FROM AssetLineage l JOIN DataAsset s ON s.AssetID=l.InputAssetID
          JOIN AssetLineage l2 ON l2.OutputAssetID=s.AssetID JOIN DataAsset b ON b.AssetID=l2.InputAssetID
          JOIN DataSource ds ON ds.SourceCode=b.SourceCode WHERE l.OutputAssetID=ta.AssetID) AS sources
FROM Quote q LEFT JOIN Customer c USING (CustomerID) JOIN GeoCounty g ON g.CountyFIPS=q.CountyFIPS
JOIN RateAdjustment ra USING (RateAdjID) JOIN ModelVersion mv ON mv.ModelID=ra.ModelID JOIN DataAsset ta ON ta.AssetID=mv.TrainingAssetID
ORDER BY q.QuotedModalPremium DESC;
