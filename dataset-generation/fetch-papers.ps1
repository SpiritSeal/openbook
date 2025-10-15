$ErrorActionPreference = 'Stop'

function New-Slug {
    param([string]$Text, [int]$MaxWords = 12)
    if (-not $Text) { return $null }
    $t = $Text.ToLower()
    $t = $t -replace 'arxiv:\s*\d{4}\.\d{4,5}(v\d+)?\s*-?\s*',''
    $t = $t -replace '<[^>]+>',''   # strip tags if any
    $t = $t -replace '&[a-z]+;',''  # strip html entities
    $t = $t -replace "[^a-z0-9\s-]"," "
    $words = ($t -split '\s+' | Where-Object { $_ -ne '' })
    if ($words.Count -gt $MaxWords) { $words = $words[0..($MaxWords-1)] }
    $slug = ($words -join '-') -replace '-+','-'
    return $slug.Trim('-')
}

function Get-ArxivIdFromUrl {
    param([string]$Url)
    if ($Url -match 'arxiv\.org/(?:abs|pdf)/([^\?#/]+)') {
        $id = $matches[1] -replace '\.pdf$',''
        return $id
    }
    return $null
}

function Get-TitleFromHtml {
    param([string]$Html)
    if ($Html -match '(?is)<title[^>]*>\s*(.*?)\s*</title>') {
        $title = $matches[1]
        # Clean common site suffixes
        $title = $title -replace '\s*[|·-]\s*arXiv.*$',''
        $title = $title -replace '\s*[|·-]\s*USENIX.*$',''
        $title = $title -replace '\s*[|·-]\s*ACM Digital Library.*$',''
        return $title.Trim()
    }
    return $null
}

function Save-Page {
    param(
        [string]$Id,
        [string]$Url,
        [string]$Type
    )
    $htmlUrl = $Url
    if ($Type -eq 'arxiv') {
        $arxivId = Get-ArxivIdFromUrl -Url $Url
        if (-not $arxivId) { throw "Could not parse arXiv id from $Url" }
        $htmlUrl = "https://ar5iv.org/html/$arxivId"
    }
    elseif ($Type -eq 'pdf') {
        return @{ id=$Id; url=$Url; status='skipped-pdf-only'; message='No native HTML; pending decision'; outfile=$null }
    }

    try {
        $resp = Invoke-WebRequest -UseBasicParsing -Uri $htmlUrl -TimeoutSec 60
        $html = $resp.Content
    }
    catch {
        return @{ id=$Id; url=$htmlUrl; status='error'; message=$_.Exception.Message; outfile=$null }
    }

    $title = Get-TitleFromHtml -Html $html
    if (-not $title) {
        # Fallback: derive from URL path
        try {
            $u = [Uri]$htmlUrl
            $last = ($u.AbsolutePath.Trim('/') -split '/')[-1]
            $title = ($last -replace '\.html?$','')
        } catch { $title = 'untitled' }
    }
    $slug = New-Slug -Text $title
    if (-not $slug) {
        $slug = (New-Slug -Text $title -MaxWords 6)
        if (-not $slug) { $slug = 'untitled' }
    }
    $outfile = Join-Path -Path 'papers-html' -ChildPath ("{0}-{1}.html" -f $Id,$slug)
    Set-Content -Path $outfile -Value $html -Encoding UTF8
    return @{ id=$Id; url=$htmlUrl; status='saved'; message='ok'; outfile=$outfile }
}

if (-not (Test-Path 'papers-html')) { New-Item -ItemType Directory -Path 'papers-html' | Out-Null }
if (-not (Test-Path 'temp-workspace')) { New-Item -ItemType Directory -Path 'temp-workspace' | Out-Null }

$items = @()
$lines = Get-Content -Path "PAPERS_LIST.md" -Encoding UTF8 | Where-Object { $_ -match '^\s*(\d+)\.\s+(\S+)' }
foreach ($l in $lines) {
    if ($l -match '^\s*(\d+)\.\s+(\S+)') {
        $id = $matches[1].PadLeft(2,'0')
        $url = $matches[2]
        if ($url -match 'arxiv\.org/(abs|pdf)') { $type='arxiv' }
        elseif ($url -match 'usenix\.org/.*/presentation/') { $type='usenix-presentation' }
        elseif ($url -match '\.pdf(\?|\#|$)') { $type='pdf' }
        elseif ($url -match 'github\.com/.*\.md') { $type='github-md' }
        else { $type='html' }
        $items += [pscustomobject]@{ Id=$id; Url=$url; Type=$type }
    }
}

$results = @()
foreach ($it in $items) {
    $r = Save-Page -Id $it.Id -Url $it.Url -Type $it.Type
    $results += [pscustomobject]$r
}

$manifestPath = 'temp-workspace/fetch-manifest.json'
$results | ConvertTo-Json -Depth 5 | Set-Content -Path $manifestPath -Encoding UTF8
Write-Output "Saved manifest to $manifestPath"
foreach ($row in $results) {
    $pathOrUrl = if ($row.outfile) { $row.outfile } else { $row.url }
    Write-Output ("{0}`t{1}`t{2}" -f $row.id,$row.status,$pathOrUrl)
}
