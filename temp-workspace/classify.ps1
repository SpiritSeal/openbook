$ErrorActionPreference = 'Stop'
$lines = Get-Content -Path "PAPERS_LIST.md" -Encoding UTF8 | Where-Object { $_ -match '^\s*\d+\.\s+\S+' }
foreach ($l in $lines) {
    if ($l -match '^\s*(\d+)\.\s+(\S+)') {
        $id = $matches[1].PadLeft(2,'0')
        $url = $matches[2]
        if ($url -match 'arxiv\.org/(abs|pdf)') { $type='arxiv' }
        elseif ($url -match 'usenix\.org/.*/presentation/') { $type='usenix-presentation' }
        elseif ($url -match '\.pdf(\?|\#|$)') { $type='pdf' }
        else { $type='html' }
        Write-Output ("{0}`t{1}`t{2}" -f $id,$type,$url)
    }
}
