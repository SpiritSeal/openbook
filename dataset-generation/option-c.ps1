$ErrorActionPreference = 'Stop'

function New-Slug {
    param([string]$Text, [int]$MaxWords = 12)
    if (-not $Text) { return 'untitled' }
    $t = $Text.ToLower()
    $t = $t -replace '<[^>]+>',''
    $t = $t -replace '&[a-z]+;',''
    $t = $t -replace "[^a-z0-9\s-]"," "
    $words = ($t -split '\s+' | Where-Object { $_ -ne '' })
    if ($words.Count -gt $MaxWords) { $words = $words[0..($MaxWords-1)] }
    ($words -join '-') -replace '-+','-'
}

function Get-TitleFromHtml {
    param([string]$Html)
    if ($Html -match '(?is)<title[^>]*>\s*(.*?)\s*</title>') {
        return $matches[1].Trim()
    }
    return $null
}

function SaveHtmlFromUrl {
    param([string]$Id,[string]$Url,[string]$FallbackSlug='')
    try {
        $headers = @{ 'User-Agent' = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36' }
        $resp = Invoke-WebRequest -UseBasicParsing -Uri $Url -TimeoutSec 60 -Headers $headers -MaximumRedirection 5
        $html = $resp.Content
    } catch {
        return @{ id=$Id; url=$Url; status='error'; message=$_.Exception.Message; outfile=$null }
    }
    $title = Get-TitleFromHtml -Html $html
    $slug = if ($title) { New-Slug $title } elseif ($FallbackSlug) { $FallbackSlug } else { 'untitled' }
    $outfile = Join-Path -Path 'papers-html' -ChildPath ("{0}-{1}.html" -f $Id,$slug)
    Set-Content -Path $outfile -Value $html -Encoding UTF8
    return @{ id=$Id; url=$Url; status='saved'; message='ok'; outfile=$outfile }
}

function SaveHtmlSnippet {
    param([string]$Id,[string]$BaseUrl,[string]$Html,[string]$FallbackSlug)
    $title = Get-TitleFromHtml -Html $Html
    $slug = if ($title) { New-Slug $title } else { $FallbackSlug }
    if (-not $slug) { $slug = 'untitled' }
    $doc = @()
    $doc += '<!doctype html>'
    $doc += '<html><head><meta charset="utf-8" />'
    $doc += ("<title>{0}</title>" -f ([System.Web.HttpUtility]::HtmlEncode($title)))
    $doc += '<base href="' + $BaseUrl + '" />'
    $doc += '<style>body{font-family:system-ui,Segoe UI,Arial,sans-serif;max-width:900px;margin:2rem auto;padding:0 1rem;} .src{font-size:12px;color:#555}</style>'
    $doc += '</head><body>'
    $doc += $Html
    $doc += ("<p class='src'>Source: <a href='{0}'>{0}</a></p>" -f $BaseUrl)
    $doc += '</body></html>'
    $outfile = Join-Path -Path 'papers-html' -ChildPath ("{0}-{1}.html" -f $Id,$slug)
    Set-Content -Path $outfile -Value ($doc -join "`n") -Encoding UTF8
    return @{ id=$Id; url=$BaseUrl; status='saved'; message='snippet'; outfile=$outfile }
}

$manifest = Get-Content -Raw -Path 'temp-workspace/fetch-manifest.json' | ConvertFrom-Json
$targets = $manifest | Where-Object { $_.status -in @('skipped-pdf-only','error') }

$results = @()
foreach ($t in $targets) {
    $id = $t.id
    $url = $t.url
    $alt = $null
    $fallbackSlug = ''

    if ($url -match 'papers\.nips\.cc/.*/5656') {
        $alt = 'https://papers.nips.cc/paper/5656-hidden-technical-debt-in-machine-learning-systems'
        $fallbackSlug = 'hidden-technical-debt-in-ml-systems'
    }
    elseif ($url -match 'eecs\.harvard\.edu/.*/2019-mapl-tillet-kung-cox\.pdf') {
        # Try PLDI MAPL 2019 talk page for Triton
        $alt = 'https://pldi19.sigplan.org/details/mapl-2019/8/Triton-An-Intermediate-Language-and-Compiler-for-Tensors'
        $fallbackSlug = 'triton-intermediate-language-and-compiler-for-tensors'
    }
    elseif ($url -match 'docs\.pytorch\.org/assets/pytorch2-2\.pdf') {
        $alt = 'https://pytorch.org/blog/pytorch-2.2/'
        $fallbackSlug = 'pytorch-2-2-release'
    }
    elseif ($url -match 'usenix\.org/.*/nsdi17.*crankshaw\.pdf') {
        $alt = 'https://www.usenix.org/conference/nsdi17/technical-sessions/presentation/crankshaw'
        $fallbackSlug = 'clipper-low-latency-online-prediction-serving-system'
    }
    elseif ($url -match 'usenix\.org/.*/osdi18.*xiao\.pdf') {
        $alt = 'https://www.usenix.org/conference/osdi18/presentation/xiao'
        $fallbackSlug = 'antman'
    }
    elseif ($url -match 'usenix\.org/.*/nsdi22.*weng\.pdf') {
        $alt = 'https://www.usenix.org/conference/nsdi22/presentation/weng'
        $fallbackSlug = 'gpusched'
    }
    elseif ($url -match 'usenix\.org/.*/osdi20.*narayanan') {
        $alt = 'https://www.usenix.org/conference/osdi20/presentation/narayanan'
        $fallbackSlug = 'osdi20-narayanan-presentation'
    }
    elseif ($url -match 'dl\.acm\.org/doi/10\.1145/2901318\.2901355') {
        $alt = 'https://dl.acm.org/doi/abs/10.1145/2901318.2901355'
        $fallbackSlug = 'acm-abs-2901318-2901355'
    }

    if ($alt) {
        $res = SaveHtmlFromUrl -Id $id -Url $alt -FallbackSlug $fallbackSlug
        if ($res.status -eq 'error') {
            # targeted fallbacks for known tricky hosts
            if ($id -eq '07') {
                $candidates = @(
                    'https://pytorch.org/blog/pytorch-2.2-release/',
                    'https://pytorch.org/blog/pytorch-2-2-release/',
                    'https://pytorch.org/blog/pytorch-2-2/'
                )
                foreach ($c in $candidates) {
                    $res = SaveHtmlFromUrl -Id $id -Url $c -FallbackSlug 'pytorch-2-2'
                    if ($res.status -eq 'saved') { break }
                }
                if ($res.status -ne 'saved') {
                    try {
                        $idx = Invoke-WebRequest -UseBasicParsing -Uri 'https://pytorch.org/blog' -TimeoutSec 60 -Headers @{ 'User-Agent'='Mozilla/5.0' }
                        if ($idx.Content -match '(?is)<a[^>]+href="([^"]*pytorch[^\"]*2[^\"]*2[^\"]*)"[^>]*>') {
                            $link = $matches[1]
                            if ($link -notmatch '^https?://') { $link = "https://pytorch.org$link" }
                            $res = SaveHtmlFromUrl -Id $id -Url $link -FallbackSlug 'pytorch-2-2'
                        }
                    } catch {}
                }
                if ($res.status -ne 'saved') {
                    try {
                        $rss = Invoke-WebRequest -UseBasicParsing -Uri 'https://pytorch.org/blog/feed.xml' -TimeoutSec 60 -Headers @{ 'User-Agent'='Mozilla/5.0' }
                        if ($rss.Content -match '(?is)<link>(https://pytorch\.org/blog/[^<]*2[^<]*2[^<]*/)</link>') {
                            $link = $matches[1]
                            $res = SaveHtmlFromUrl -Id $id -Url $link -FallbackSlug 'pytorch-2-2'
                        }
                    } catch {}
                }
            }
            elseif ($id -eq '21') {
                $candidates = @(
                    'https://www.usenix.org/conference/osdi20/presentation/narayanan-deepak',
                    'https://www.usenix.org/conference/osdi20/presentation/narayanan'
                )
                foreach ($c in $candidates) {
                    $res = SaveHtmlFromUrl -Id $id -Url $c -FallbackSlug 'osdi20-narayanan'
                    if ($res.status -eq 'saved') { break }
                }
            }
            elseif ($id -eq '06') {
                try {
                    $home = Invoke-WebRequest -UseBasicParsing -Uri 'https://pldi19.sigplan.org/home/mapl-2019' -TimeoutSec 60
                    if ($home.Content -match '(?is)<a[^>]+href="([^"]+)"[^>]*>[^<]*Triton[^<]*</a>') {
                        $link = $matches[1]
                        if ($link -notmatch '^https?://') { $link = "https://pldi19.sigplan.org$link" }
                        $res = SaveHtmlFromUrl -Id $id -Url $link -FallbackSlug 'triton-mapl-2019'
                    } else {
                        # Try Harvard publications index for an HTML entry
                        $pub = Invoke-WebRequest -UseBasicParsing -Uri 'https://www.eecs.harvard.edu/~htk/publication/' -TimeoutSec 60
                        $snippet = $null
                        if ($pub.Content -match '(?is)<li[^>]*>[^<]*Triton[^<]*</li>') { $snippet = $matches[0] }
                        elseif ($pub.Content -match '(?is)<p[^>]*>[^<]*Triton[^<]*</p>') { $snippet = $matches[0] }
                        if ($snippet) {
                            $res = SaveHtmlSnippet -Id $id -BaseUrl 'https://www.eecs.harvard.edu/~htk/publication/' -Html $snippet -FallbackSlug 'triton-mapl-2019'
                        }
                        if ($res.status -ne 'saved') {
                            try {
                                $mapl = Invoke-WebRequest -UseBasicParsing -Uri 'https://mapl19.csail.mit.edu' -TimeoutSec 60
                                if ($mapl.Content -match '(?is)<a[^>]+href="([^"]+)"[^>]*>[^<]*Triton[^<]*</a>') {
                                    $mlink = $matches[1]
                                    if ($mlink -notmatch '^https?://') { $mlink = "https://mapl19.csail.mit.edu/$mlink" }
                                    $res = SaveHtmlFromUrl -Id $id -Url $mlink -FallbackSlug 'triton-mapl-2019'
                                }
                            } catch {}
                        }
                    }
                } catch {}
            }
            elseif ($id -eq '20') {
                $candidates = @(
                    'https://doi.org/10.1145/2901318.2901355',
                    'https://dl.acm.org/doi/abs/10.1145/2901318.2901355',
                    'https://dl.acm.org/doi/10.1145/2901318.2901355',
                    'https://dl.acm.org/doi/10.1145/2901318.2901355?preflayout=flat',
                    'https://dl.acm.org/doi/abs/10.1145/2901318.2901355?preflayout=flat'
                )
                foreach ($c in $candidates) {
                    $res = SaveHtmlFromUrl -Id $id -Url $c -FallbackSlug 'acm-2901318-2901355'
                    if ($res.status -eq 'saved') { break }
                }
            }
        }
        $results += [pscustomobject]$res
    } else {
        $results += [pscustomobject]@{ id=$id; url=$url; status='no-alternative-rule'; message='no rule'; outfile=$null }
    }
}

# Write a supplemental manifest
$suppPath = 'temp-workspace/option-c-results.json'
$results | ConvertTo-Json -Depth 5 | Set-Content -Path $suppPath -Encoding UTF8
Write-Output "Saved results to $suppPath"
foreach ($row in $results) {
    $pathOrUrl = if ($row.outfile) { $row.outfile } else { $row.url }
    Write-Output ("{0}`t{1}`t{2}" -f $row.id,$row.status,$pathOrUrl)
}
