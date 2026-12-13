param(
    [Parameter(Mandatory)]
    [ValidateSet('Queue', 'Claim', 'Drafted')]
    [string]$Action,
    [string]$Reservation,
    [string]$DraftId
)

$ErrorActionPreference = 'Stop'
$credentialFile = Join-Path $env:LOCALAPPDATA 'HotdogFighting/owner-lineup-outreach.dpapi'
$secureKey = ConvertTo-SecureString -String ((Get-Content -Raw -LiteralPath $credentialFile).Trim())
$key = [System.Net.NetworkCredential]::new('', $secureKey).Password
$apiBase = 'https://hotdogfighting.com/api/lineup-outreach'
$httpParameters = @{
    Uri = "$apiBase/$($Action.ToLowerInvariant())"
    Headers = @{ Authorization = "Bearer $key" }
    TimeoutSec = 30
    MaximumRedirection = 0
}

if ($Action -ne 'Queue') {
    $httpParameters.Method = 'Post'
    $httpParameters.ContentType = 'application/json'
    $httpParameters.Body = '{}'
}
if ($Action -eq 'Drafted') {
    if ($Reservation -notmatch '^[A-Za-z0-9_-]{32}$' -or $DraftId -notmatch '^[A-Za-z0-9_-]{1,160}$') {
        throw 'A reservation and Gmail draft ID are required.'
    }
    $httpParameters.Body = @{ reservation = $Reservation; draft_id = $DraftId } | ConvertTo-Json -Compress
}
Invoke-RestMethod @httpParameters | ConvertTo-Json -Depth 8 -Compress
