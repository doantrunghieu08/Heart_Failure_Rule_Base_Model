Add-Type -AssemblyName System.IO.Compression.FileSystem
$out = Join-Path $PSScriptRoot 'extracted'
New-Item -ItemType Directory -Force -Path $out | Out-Null
function Read-ZipText($zip, $name) {
  $entry=$zip.GetEntry($name)
  if (!$entry) { return '' }
  $reader=New-Object IO.StreamReader($entry.Open())
  try { return $reader.ReadToEnd() } finally { $reader.Dispose() }
}
$doc=[IO.Compression.ZipFile]::OpenRead((Join-Path (Get-Location) 'docs\Rules-based_Suy tim.docx'))
try {
 [xml]$xml=Read-ZipText $doc 'word/document.xml'
 $ns=New-Object Xml.XmlNamespaceManager($xml.NameTable); $ns.AddNamespace('w','http://schemas.openxmlformats.org/wordprocessingml/2006/main'); $ns.AddNamespace('m','http://schemas.openxmlformats.org/officeDocument/2006/math')
 $i=0; $lines=foreach($p in $xml.SelectNodes('//w:body//w:p',$ns)) { $i++; "P$i`t"+(($p.SelectNodes('.//w:t | .//m:t',$ns)|ForEach-Object {$_.InnerText}) -join '') }
 $lines | Set-Content -Encoding utf8 (Join-Path $out 'rules.txt')
} finally {$doc.Dispose()}
$paths=@((Get-ChildItem docs -Filter *.xlsx).FullName,(Get-ChildItem D:\Downloads -Filter 'Suy tim_9.11.xlsx').FullName)
foreach($path in $paths) {
 $zip=[IO.Compression.ZipFile]::OpenRead($path)
 try {
  $strings=@(); $sst=Read-ZipText $zip 'xl/sharedStrings.xml'
  if($sst) { [xml]$sx=$sst; $strings=@($sx.sst.si | ForEach-Object {if($_.t){[string]$_.t}else{($_.r|ForEach-Object {$_.t}) -join ''}}) }
  [xml]$wb=Read-ZipText $zip 'xl/workbook.xml'; [xml]$rel=Read-ZipText $zip 'xl/_rels/workbook.xml.rels'
  $result=@()
  foreach($sheet in $wb.workbook.sheets.sheet) {
   $id=$sheet.GetAttribute('id','http://schemas.openxmlformats.org/officeDocument/2006/relationships')
   $target=($rel.Relationships.Relationship|Where-Object Id -eq $id).Target
   $part=if($target.StartsWith('/')){$target.TrimStart('/')}else{'xl/'+$target}
   [xml]$sx=Read-ZipText $zip $part
   $rows=@(foreach($row in $sx.worksheet.sheetData.row) {
    $cells=@(foreach($c in $row.c) {
     $v=[string]$c.v
     if($c.t -eq 's'){$v=$strings[[int]$v]}elseif($c.t -eq 'inlineStr'){$v=($c.is.InnerText)}
     if($v -ne '' -or $c.f){[ordered]@{cell=[string]$c.r; value=$v; formula=[string]$c.f}}
    })
    if($cells.Count){[ordered]@{row=[int]$row.r;cells=$cells}}
   })
   $result += [ordered]@{sheet=[string]$sheet.name;dimension=[string]$sx.worksheet.dimension.ref;merges=@($sx.worksheet.mergeCells.mergeCell|ForEach-Object {$_.ref});rows=$rows}
  }
  $stem=[IO.Path]::GetFileNameWithoutExtension($path)
  $result|ConvertTo-Json -Depth 12|Set-Content -Encoding utf8 (Join-Path $out ($stem+'.json'))
  $summary=foreach($s in $result){"SHEET: $($s.sheet) DIM: $($s.dimension) ROWS: $($s.rows.Count)";foreach($r in $s.rows){($r.cells|ForEach-Object {"$($_.cell)=$($_.value)"}) -join ' | '}}
  $summary|Set-Content -Encoding utf8 (Join-Path $out ($stem+'.txt'))
 } finally {$zip.Dispose()}
}
