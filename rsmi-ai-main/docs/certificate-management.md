# Certificate Management

This document explains how to manage SSL certificates for the Azure domain `rsmi.poc.azure.mskcc.org`, including how to update expired certificates.

## Overview

The app uses a custom SSL certificate for the Azure domain to resolve certificate validation issues on Android devices. The certificate is embedded in the Android app and referenced through the network security configuration.

## Current Setup

- **Certificate File**: `android/app/src/main/res/raw/poc_azure_mskcc_org.crt`
- **Network Config**: `android/app/src/main/res/xml/network_security_config.xml`

## When to Update the Certificate

You need to update the certificate when:

1. **Certificate expires** (check expiration date)
2. **Domain changes** (if the Azure URL changes)
3. **Certificate authority changes**
4. **Security requirements change**

## Checking Certificate Expiration

### Method 1: Browser Check

1. Open `https://rsmi.poc.azure.mskcc.org` in your browser
2. Click the lock icon in the address bar
3. View certificate details to see expiration date

### Method 2: Command Line Check

```bash
# Check certificate expiration
openssl s_client -connect rsmi.poc.azure.mskcc.org:443 -servername rsmi.poc.azure.mskcc.org 2>/dev/null | openssl x509 -noout -dates

# Or get more detailed info
openssl s_client -connect rsmi.poc.azure.mskcc.org:443 -servername rsmi.poc.azure.mskcc.org 2>/dev/null | openssl x509 -noout -text
```

### Method 3: Online Tools

Use SSL checker tools like:

- [SSL Labs SSL Test](https://www.ssllabs.com/ssltest/)
- [DigiCert SSL Certificate Checker](https://www.digicert.com/help/)

## How to Update the Certificate

### Step 1: Download the New Certificate

#### Option A: Export from Browser

1. Navigate to `https://rsmi.poc.azure.mskcc.org`
2. Click the lock icon → "Connection is secure" → "Certificate is valid"
3. Go to "Details" tab → "Export"
4. Save as `poc_azure_mskcc_org.crt`

#### Option B: Download via Command Line

```bash
# Download the certificate
echo | openssl s_client -connect rsmi.poc.azure.mskcc.org:443 -servername rsmi.poc.azure.mskcc.org 2>/dev/null | openssl x509 > poc_azure_mskcc_org.crt

# Verify the certificate
openssl x509 -in poc_azure_mskcc_org.crt -text -noout
```

#### Option C: Contact Azure Administrator

If you manage the Azure environment, download the certificate from the Azure portal or contact your Azure administrator.

### Step 2: Replace the Certificate File

1. **Backup the old certificate** (optional but recommended):

   ```bash
   cp android/app/src/main/res/raw/poc_azure_mskcc_org.crt android/app/src/main/res/raw/poc_azure_mskcc_org.crt.backup
   ```

2. **Replace with new certificate**:

   ```bash
   # Copy the new certificate to the correct location
   cp /path/to/new/poc_azure_mskcc_org.crt android/app/src/main/res/raw/poc_azure_mskcc_org.crt
   ```

3. **Verify the file is in place**:
   ```bash
   ls -la android/app/src/main/res/raw/
   ```

### Step 3: Update Network Security Configuration (if needed)

The network security configuration should automatically use the new certificate, but verify the configuration in `android/app/src/main/res/xml/network_security_config.xml`:

```xml
<!-- Azure domain with specific certificate -->
<domain-config cleartextTrafficPermitted="false">
  <domain includeSubdomains="true">rsmi.poc.azure.mskcc.org</domain>
  <domain includeSubdomains="true">poc.azure.mskcc.org</domain>
  <trust-anchors>
    <!-- Trust the specific certificate first -->
    <certificates src="@raw/poc_azure_mskcc_org"/>
    <!-- Also trust system certificates as fallback -->
    <certificates src="system" />
    <certificates src="user" />
  </trust-anchors>
</domain-config>
```

**Note**: If the certificate filename needs to change, update the `src="@raw/[filename]"` reference accordingly.

### Step 4: Rebuild and Test the App

1. **Sync Capacitor**:

   ```bash
   npx cap sync android
   ```

2. **Build and run the app**:

   ```bash
   npx cap run android
   ```

3. **Test certificate validation**:
   - Try to join a meeting
   - Check the app logs for certificate errors
   - Verify network requests succeed

## Troubleshooting

### Certificate Still Not Working

1. **Verify certificate format**: Ensure the certificate is in PEM format (text file starting with `-----BEGIN CERTIFICATE-----`)

2. **Check certificate chain**: You might need the full certificate chain including intermediate certificates:

   ```bash
   # Download full certificate chain
   openssl s_client -connect rsmi.poc.azure.mskcc.org:443 -servername rsmi.poc.azure.mskcc.org -showcerts 2>/dev/null
   ```

3. **Verify domain names**: Ensure the certificate includes the correct domain names:

   ```bash
   openssl x509 -in poc_azure_mskcc_org.crt -text -noout | grep -A1 "Subject Alternative Name"
   ```

4. **Check Android logs**: Use `adb logcat` to see detailed certificate validation errors

### Clean Build Required

Sometimes Android caches old certificates. Try:

```bash
# Clean and rebuild
cd android
./gradlew clean
cd ..
npx cap sync android
npx cap run android
```

## Best Practices

1. **Monitor Certificate Expiration**: Set up monitoring or calendar reminders before certificate expiration
2. **Test in Development**: Always test certificate updates in a development environment first
3. **Keep Backups**: Save old certificates before replacing them
4. **Document Changes**: Update this document if the process changes
5. **Coordinate Updates**: Ensure server-side certificate updates are coordinated with app updates

## Security Considerations

- **Certificate Pinning**: This setup pins the certificate for specific domains only
- **Fallback Security**: The HTTP client fallback maintains security by validating system certificates
- **Regular Updates**: Regularly update certificates even before expiration for security
- **Validate Sources**: Always verify you're downloading certificates from trusted sources

## Related Files

- `android/app/src/main/res/raw/poc_azure_mskcc_org.crt` - The certificate file
- `android/app/src/main/res/xml/network_security_config.xml` - Network security configuration
- `android/app/src/main/AndroidManifest.xml` - References the network security config
- `src/lib/http.ts` - HTTP client with automatic fallback
- `src/config.ts` - App configuration including API URLs
