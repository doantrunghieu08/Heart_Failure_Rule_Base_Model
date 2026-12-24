$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.IO.Compression.FileSystem
$root='D:\Heart_Failure_Rule_Base_Model'
$out=Join-Path $root 'deliverables\Thiet_ke_he_thong_suy_tim'
$zip=[IO.Compression.ZipFile]::OpenRead((Join-Path $out 'Phan_tich_thiet_ke_he_thong.docx'))
$xmls=0
try {
 foreach($entry in $zip.Entries|Where-Object {$_.FullName -match '\.(xml|rels)$'}) {
  $rd=[IO.StreamReader]::new($entry.Open());try{[xml]$x=$rd.ReadToEnd();$xmls++}finally{$rd.Dispose()}
 }
 $e=$zip.GetEntry('word/document.xml');$rd=[IO.StreamReader]::new($e.Open());try{[xml]$doc=$rd.ReadToEnd()}finally{$rd.Dispose()}
 $ns=[Xml.XmlNamespaceManager]::new($doc.NameTable);$ns.AddNamespace('w','http://schemas.openxmlformats.org/wordprocessingml/2006/main');$ns.AddNamespace('a','http://schemas.openxmlformats.org/drawingml/2006/main')
 $tables=$doc.SelectNodes('//w:tbl',$ns)
 foreach($t in $tables) {
  $sum=0;foreach($w in $t.SelectNodes('w:tblGrid/w:gridCol',$ns)){$sum+=[int]$w.GetAttribute('w','http://schemas.openxmlformats.org/wordprocessingml/2006/main')}
  if($sum -ne 9360){throw 'Invalid table width'}
  foreach($tr in $t.SelectNodes('w:tr',$ns)){$sum=0;foreach($w in $tr.SelectNodes('w:tc/w:tcPr/w:tcW',$ns)){$sum+=[int]$w.GetAttribute('w','http://schemas.openxmlformats.org/wordprocessingml/2006/main')};if($sum -ne 9360){throw 'Invalid cell geometry'}}
 }
 $images=$doc.SelectNodes('//a:blip',$ns).Count
 if($images -ne 15){throw 'Expected 15 document figures'}
 foreach($s in @('Title','Heading1','Heading2','Heading3','Normal','TableText','Code')){[xml]$ss=Get-Content -Raw -Encoding utf8 (Join-Path $root 'work\docx_package\word\styles.xml');if(!($ss.styles.style|Where-Object styleId -eq $s)){throw 'Missing style'}}
 foreach($p in Get-ChildItem (Join-Path $out 'contracts') -Filter *.json){Get-Content -Raw -Encoding utf8 $p.FullName|ConvertFrom-Json|Out-Null}
 $d=@(Import-Csv -Encoding utf8 (Join-Path $out 'phu_luc\tu_dien_206_bien.csv'))
 $c=@(Import-Csv -Encoding utf8 (Join-Path $out 'phu_luc\bao_phu_206_bien.csv'))
 $m=@(Import-Csv -Encoding utf8 (Join-Path $out 'phu_luc\anh_xa_29_cot.csv'))
 $r=@(Import-Csv -Encoding utf8 (Join-Path $out 'phu_luc\rules_catalog.csv'))
 $tests=@(Import-Csv -Encoding utf8 (Join-Path $out 'phu_luc\kiem_thu.csv'))
 if($d.Count -ne 206 -or $c.Count -ne 206 -or $m.Count -ne 29 -or $r.Count -ne 23 -or $tests.Count -ne 40){throw 'Count mismatch'}
 if(@($d.ten_bien|Sort-Object -Unique).Count -ne 206){throw 'Duplicate dictionary keys'}
 if(@(Compare-Object $d.ten_bien $c.ten_bien).Count){throw 'Coverage mismatch'}
 $report=[ordered]@{xml_parts_valid=$xmls;tables=$tables.Count;document_images=$images;dictionary_rows=$d.Count;coverage_rows=$c.Count;mapping_rows=$m.Count;rules=$r.Count;test_specifications=$tests.Count;word_visual_render='NOT_COMPLETED: LibreOffice absent; Word COM unavailable';software_test_execution='NOT_APPLICABLE: design artifacts only'}
 $report|ConvertTo-Json|Set-Content -Encoding utf8 (Join-Path $root 'work\qa\structural_audit.json')
 $report|ConvertTo-Json
} finally {$zip.Dispose()}
