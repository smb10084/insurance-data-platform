// Project Part II - Azure landing zone for the insurance hybrid data platform
// Deploys: ADLS Gen2 data lake (bronze/silver/gold/catalog + lifecycle retention), Azure Database for MySQL Flexible Server
// (hybrid logical schema), Azure Data Factory (ingestion) with managed identity, Key Vault (secrets).
// Deploy:  az deployment group create -g <rg> -f main.bicep -p mysqlAdminPassword=<secret> clientIp=<your public IP>

@description('Azure region')
param location string = resourceGroup().location
@description('Short prefix for resource names (lowercase letters/digits)')
@maxLength(10)
param prefix string = 'insedm'
@description('MySQL administrator login')
param mysqlAdminLogin string = 'edmadmin'
@secure()
@description('MySQL administrator password')
param mysqlAdminPassword string
@description('Your public IP, allowed through the MySQL firewall for loading data')
param clientIp string

var suffix = uniqueString(resourceGroup().id)
var lakeName = toLower('${prefix}lake${take(suffix, 6)}')
var zones = [ 'bronze', 'silver', 'gold', 'catalog' ]

// ---------------- Data lake (ADLS Gen2 = StorageV2 with hierarchical namespace) ----------------
resource lake 'Microsoft.Storage/storageAccounts@2023-01-01' = {
  name: lakeName
  location: location
  kind: 'StorageV2'
  sku: { name: 'Standard_LRS' }
  properties: {
    isHnsEnabled: true                 // hierarchical namespace -> Data Lake Storage Gen2 (abfss://)
    minimumTlsVersion: 'TLS1_2'
    allowBlobPublicAccess: false
    supportsHttpsTrafficOnly: true
    accessTier: 'Hot'
  }
}
resource blobSvc 'Microsoft.Storage/storageAccounts/blobServices@2023-01-01' = {
  parent: lake
  name: 'default'
}
resource containers 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-01-01' = [for z in zones: {
  parent: blobSvc
  name: z
  properties: { publicAccess: 'None' }
}]
// Data retention standard (Part I) applied to raw data: bronze -> cool after 90 days, archive after 365, delete after 7 years
resource lifecycle 'Microsoft.Storage/storageAccounts/managementPolicies@2023-01-01' = {
  parent: lake
  name: 'default'
  properties: {
    policy: {
      rules: [ {
        enabled: true
        name: 'bronze-retention'
        type: 'Lifecycle'
        definition: {
          filters: { blobTypes: [ 'blockBlob' ], prefixMatch: [ 'bronze/' ] }
          actions: { baseBlob: {
            tierToCool: { daysAfterModificationGreaterThan: 90 }
            tierToArchive: { daysAfterModificationGreaterThan: 365 }
            delete: { daysAfterModificationGreaterThan: 2555 }
          } }
        }
      } ]
    }
  }
}

// ---------------- Relational ODS: Azure Database for MySQL Flexible Server ----------------
resource mysql 'Microsoft.DBforMySQL/flexibleServers@2023-12-30' = {
  name: '${prefix}-mysql-${take(suffix, 6)}'
  location: location
  sku: { name: 'Standard_B1ms', tier: 'Burstable' }   // smallest tier - adequate for the course data volume
  properties: {
    version: '8.0.21'
    administratorLogin: mysqlAdminLogin
    administratorLoginPassword: mysqlAdminPassword
    storage: { storageSizeGB: 20, autoGrow: 'Enabled' }
    backup: { backupRetentionDays: 7, geoRedundantBackup: 'Disabled' }
    highAvailability: { mode: 'Disabled' }
  }
}
resource edmDb 'Microsoft.DBforMySQL/flexibleServers/databases@2023-12-30' = {
  parent: mysql
  name: 'insurance_edm'
  properties: { charset: 'utf8mb4', collation: 'utf8mb4_unicode_ci' }
}
resource fwClient 'Microsoft.DBforMySQL/flexibleServers/firewallRules@2023-12-30' = {
  parent: mysql
  name: 'allow-client'
  properties: { startIpAddress: clientIp, endIpAddress: clientIp }
}
resource fwAzure 'Microsoft.DBforMySQL/flexibleServers/firewallRules@2023-12-30' = {
  parent: mysql
  name: 'allow-azure-services'      // lets Data Factory reach the server; use private endpoints in production
  properties: { startIpAddress: '0.0.0.0', endIpAddress: '0.0.0.0' }
}

// ---------------- Ingestion: Azure Data Factory with a managed identity ----------------
resource adf 'Microsoft.DataFactory/factories@2018-06-01' = {
  name: '${prefix}-adf-${take(suffix, 6)}'
  location: location
  identity: { type: 'SystemAssigned' }
  properties: {}
}
// Storage Blob Data Contributor for ADF on the lake (no keys in pipelines)
resource adfLakeRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(lake.id, adf.id, 'blob-contributor')
  scope: lake
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', 'ba92f5b4-2d11-453d-a403-e96b0029c9fe')
    principalId: adf.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

// ---------------- Secrets ----------------
resource kv 'Microsoft.KeyVault/vaults@2023-07-01' = {
  name: '${prefix}-kv-${take(suffix, 6)}'
  location: location
  properties: {
    tenantId: subscription().tenantId
    sku: { family: 'A', name: 'standard' }
    enableRbacAuthorization: true
    enableSoftDelete: true
  }
}
resource kvSecret 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  parent: kv
  name: 'mysql-admin-password'
  properties: { value: mysqlAdminPassword }
}

output lakeAccount string = lake.name
output lakeDfsEndpoint string = lake.properties.primaryEndpoints.dfs
output mysqlHost string = mysql.properties.fullyQualifiedDomainName
output dataFactory string = adf.name
output keyVault string = kv.name
