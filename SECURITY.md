# Security

Do not report or commit secrets, API credentials, payment information, personal data, or local database files.

For suspected vulnerabilities, contact the repository owner privately through GitHub. Do not publish exploit details or credentials in public issues.

The application currently uses Windows DPAPI for local eBay app credentials. This does not make it safe to commit local credential stores; those files must remain outside the repository.
