$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.IO.Compression.FileSystem
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.Drawing
$root='D:\Heart_Failure_Rule_Base_Model'
$out=Join-Path $root 'deliverables\Thiet_ke_he_thong_suy_tim'
$data=Get-Content -Raw -Encoding utf8 (Join-Path $root 'work\blocks.json')|ConvertFrom-Json
$drawings=Get-Content -Raw -Encoding utf8 (Join-Path $root 'work\drawings.json')|ConvertFrom-Json
$fontFamily='Arial'
$ink=[Drawing.ColorTranslator]::FromHtml('#18324a')
$stroke=[Drawing.ColorTranslator]::FromHtml('#54718b')
function Draw-Text($g,$item) {
 $size=if($item.size){[single]$item.size}else{[single]17}
 $font=[Drawing.Font]::new($fontFamily,$size,[Drawing.FontStyle]::Regular,[Drawing.GraphicsUnit]::Pixel)
 $brush=[Drawing.SolidBrush]::new($ink)
 $fmt=[Drawing.StringFormat]::new()
 $fmt.Alignment=if($item.align -eq 'left'){[Drawing.StringAlignment]::Near}else{[Drawing.StringAlignment]::Center}
 $fmt.LineAlignment=[Drawing.StringAlignment]::Center
 $rect=[Drawing.RectangleF]::new([single]($item.x+7),[single]$item.y,[single]($item.w-14),[single]$item.h)
 $g.DrawString([string]$item.text,$font,$brush,$rect,$fmt)
 $font.Dispose();$brush.Dispose();$fmt.Dispose()
}
foreach($d in $drawings) {
 $bmp=[Drawing.Bitmap]::new([int]($d.w*1.5),[int]($d.h*1.5))
 $g=[Drawing.Graphics]::FromImage($bmp);$g.Clear([Drawing.Color]::White);$g.ScaleTransform(1.5,1.5)
 $g.SmoothingMode=[Drawing.Drawing2D.SmoothingMode]::AntiAlias
 $g.TextRenderingHint=[Drawing.Text.TextRenderingHint]::AntiAliasGridFit
 foreach($i in $d.items) {
  $pen=[Drawing.Pen]::new($stroke,[single]2)
  if($i.type -eq 'line') {
   if($i.dashed){$pen.DashStyle=[Drawing.Drawing2D.DashStyle]::Dash}
   if($i.arrow){$pen.CustomEndCap=[Drawing.Drawing2D.AdjustableArrowCap]::new(5,6)}
   $g.DrawLine($pen,[single]$i.x1,[single]$i.y1,[single]$i.x2,[single]$i.y2)
   if($i.label) {
    $mx=($i.x1+$i.x2)/2;$my=($i.y1+$i.y2)/2;$ww=[Math]::Min($d.w-20,[Math]::Max(120,$i.label.Length*9.5+20))
    $offset=if($i.labelOffset){$i.labelOffset}else{28}
    $g.FillRectangle([Drawing.Brushes]::White,[single]($mx-$ww/2),[single]($my-$offset),[single]$ww,[single]24)
    Draw-Text $g @{x=$mx-$ww/2;y=$my-$offset-3;w=$ww;h=24;text=$i.label;size=15}
   }
  } elseif($i.type -eq 'text'){Draw-Text $g $i}
  else {
   $fill=[Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml($i.fill))
   $r=[Drawing.RectangleF]::new([single]$i.x,[single]$i.y,[single]$i.w,[single]$i.h)
   if($i.type -eq 'ellipse'){$g.FillEllipse($fill,$r);$g.DrawEllipse($pen,$r)}
   elseif($i.type -eq 'diamond') {
    [Drawing.PointF[]]$pts=@([Drawing.PointF]::new($i.x+$i.w/2,$i.y),[Drawing.PointF]::new($i.x+$i.w,$i.y+$i.h/2),[Drawing.PointF]::new($i.x+$i.w/2,$i.y+$i.h),[Drawing.PointF]::new($i.x,$i.y+$i.h/2))
    $g.FillPolygon($fill,$pts);$g.DrawPolygon($pen,$pts)
   } else {$g.FillRectangle($fill,$r);$g.DrawRectangle($pen,$i.x,$i.y,$i.w,$i.h);if($i.type -eq 'store'){$g.DrawLine($pen,$i.x,$i.y+12,$i.x+$i.w,$i.y+12);$g.DrawLine($pen,$i.x,$i.y+$i.h-12,$i.x+$i.w,$i.y+$i.h-12)}}
   Draw-Text $g $i
   $fill.Dispose()
  }
  $pen.Dispose()
 }
 $bmp.Save((Join-Path $out ('so_do\'+$d.id+'.png')),[Drawing.Imaging.ImageFormat]::Png)
 $g.Dispose();$bmp.Dispose()
}
$stage=Join-Path $root 'work\docx_package'
foreach($p in @('word','word\_rels','word\media','_rels','docProps')){New-Item -Force -ItemType Directory -Path (Join-Path $stage $p)|Out-Null}
$utf=[Text.UTF8Encoding]::new($false)
function Write-Utf($p,$s){[IO.File]::WriteAllText((Join-Path $stage $p),$s,$utf)}
function E($s){[Security.SecurityElement]::Escape([string]$s)}
function P($text,$style='Normal',$extra='') {
 $paras=@(); foreach($line in ([string]$text -split "`n")){$paras+='<w:p><w:pPr><w:pStyle w:val="'+$style+'"/>'+$extra+'</w:pPr><w:r><w:t xml:space="preserve">'+(E $line)+'</w:t></w:r></w:p>'}; return ($paras -join '')
}
$body=[Text.StringBuilder]::new()
$rels=[Collections.Generic.List[string]]::new()
$rels.Add('<Relationship Id="rIdStyles" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>')
$rels.Add('<Relationship Id="rIdNumbering" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/numbering" Target="numbering.xml"/>')
$rels.Add('<Relationship Id="rIdHeader" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/header" Target="header1.xml"/>')
$rels.Add('<Relationship Id="rIdFooter" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/>')
$rels.Add('<Relationship Id="rIdSettings" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/settings" Target="settings.xml"/>')
$index=0;$bookmark=0
foreach($b in $data.blocks) {
 if($b.type -eq 'heading') {
  $bookmark++;$style=if($index -eq 0){'Title'}else{'Heading'+$b.level}
  if($b.level -eq 1 -and $index -gt 0 -and $bookmark -eq 3) {
   [void]$body.Append((P 'Mục lục' 'Heading2'))
   $bm=0;foreach($h in $data.blocks|Where-Object type -eq 'heading'){$bm++;if($h.level -eq 1 -and $bm -gt 1){[void]$body.Append('<w:p><w:pPr><w:pStyle w:val="TOC1"/></w:pPr><w:hyperlink w:anchor="s'+$bm+'"><w:r><w:t>'+(E $h.text)+'</w:t></w:r></w:hyperlink></w:p>')}}
   [void]$body.Append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')
  }
  [void]$body.Append('<w:p><w:pPr><w:pStyle w:val="'+$style+'"/></w:pPr><w:bookmarkStart w:id="'+$bookmark+'" w:name="s'+$bookmark+'"/><w:r><w:t>'+(E $b.text)+'</w:t></w:r><w:bookmarkEnd w:id="'+$bookmark+'"/></w:p>')
 } elseif($b.type -eq 'paragraph'){[void]$body.Append((P $b.text))}
 elseif($b.type -eq 'numbered'){[void]$body.Append((P $b.text 'ListParagraph' '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr>'))}
 elseif($b.type -eq 'code'){[void]$body.Append((P $b.text 'Code'))}
 elseif($b.type -eq 'table') {
  $cols=$b.rows[0].Count
  $widths=switch($cols){2 {@(2700,6660)} 3 {@(2000,3400,3960)} 4 {@(1650,2700,2400,2610)} default {@(9360)}}
  [void]$body.Append('<w:tbl><w:tblPr><w:tblW w:w="9360" w:type="dxa"/><w:tblInd w:w="120" w:type="dxa"/><w:tblLayout w:type="fixed"/><w:tblBorders><w:top w:val="single" w:sz="4" w:color="BAC8D4"/><w:left w:val="single" w:sz="4" w:color="BAC8D4"/><w:bottom w:val="single" w:sz="4" w:color="BAC8D4"/><w:right w:val="single" w:sz="4" w:color="BAC8D4"/><w:insideH w:val="single" w:sz="4" w:color="BAC8D4"/><w:insideV w:val="single" w:sz="4" w:color="BAC8D4"/></w:tblBorders><w:tblCellMar><w:top w:w="80" w:type="dxa"/><w:bottom w:w="80" w:type="dxa"/><w:start w:w="120" w:type="dxa"/><w:end w:w="120" w:type="dxa"/></w:tblCellMar></w:tblPr><w:tblGrid>')
  foreach($w in $widths){[void]$body.Append('<w:gridCol w:w="'+$w+'"/>')};[void]$body.Append('</w:tblGrid>')
  $ri=0;foreach($row in $b.rows){[void]$body.Append('<w:tr><w:trPr><w:cantSplit/>'+$(if($ri -eq 0){'<w:tblHeader/>'})+'</w:trPr>');$ci=0;foreach($cell in $row){[void]$body.Append('<w:tc><w:tcPr><w:tcW w:w="'+$widths[$ci]+'" w:type="dxa"/><w:vAlign w:val="center"/>'+$(if($ri -eq 0){'<w:shd w:fill="E8EEF5"/>'})+'</w:tcPr>'+(P $cell $(if($ri -eq 0){'TableHeader'}else{'TableText'}))+'</w:tc>');$ci++};[void]$body.Append('</w:tr>');$ri++}
  [void]$body.Append('</w:tbl>');[void]$body.Append((P '' 'TableGap'))
 } elseif($b.type -eq 'diagram') {
  $d=$data.drawings|Where-Object id -eq $b.id
  $cx=[long](6.5*914400);$cy=[long]($cx*$d.h/$d.w)
  if($cy -gt 5200000){$cx=[long]($cx*5200000/$cy);$cy=5200000}
  $rid='rIdImg'+$b.id.Substring(0,2);$img='img'+$b.id.Substring(0,2)+'.png';$num=[int]$b.id.Substring(0,2)
  Copy-Item -LiteralPath (Join-Path $out ('so_do\'+$b.id+'.png')) -Destination (Join-Path $stage ('word\media\'+$img))
  $rels.Add('<Relationship Id="'+$rid+'" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/'+$img+'"/>')
  [void]$body.Append('<w:p><w:pPr><w:pStyle w:val="Figure"/><w:keepNext/></w:pPr><w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="'+$cx+'" cy="'+$cy+'"/><wp:docPr id="'+$num+'" name="Figure '+$num+'" descr="'+(E $d.title)+'"/><a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:nvPicPr><pic:cNvPr id="0" name="'+$img+'"/><pic:cNvPicPr/></pic:nvPicPr><pic:blipFill><a:blip r:embed="'+$rid+'"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="'+$cx+'" cy="'+$cy+'"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>')
  [void]$body.Append((P ('Hinh '+$num+'. '+$d.title) 'Caption'))
 }
 $index++
}
$sect='<w:sectPr><w:headerReference w:type="default" r:id="rIdHeader"/><w:footerReference w:type="default" r:id="rIdFooter"/><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="708" w:footer="708"/><w:cols w:space="720"/></w:sectPr>'
Write-Utf 'word\document.xml' ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"><w:body>'+$body.ToString()+$sect+'</w:body></w:document>')
$styles=[Text.StringBuilder]::new()
[void]$styles.Append('<?xml version="1.0" encoding="UTF-8"?><w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:eastAsia="Calibri"/><w:sz w:val="22"/><w:color w:val="18324A"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:before="0" w:after="120" w:line="300" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>')
function Style($id,$name,$size,$color,$before,$after,$line,$bold=$false,$outline=-1,$keep=$false,$jc='left') {
 $xml='<w:style w:type="paragraph" w:styleId="'+$id+'"><w:name w:val="'+$name+'"/>'+$(if($id -ne 'Normal'){'<w:basedOn w:val="Normal"/>'})+'<w:pPr><w:spacing w:before="'+$before+'" w:after="'+$after+'" w:line="'+$line+'" w:lineRule="auto"/><w:jc w:val="'+$jc+'"/>'+$(if($outline -ge 0){'<w:outlineLvl w:val="'+$outline+'"/>'})+$(if($keep){'<w:keepNext/><w:keepLines/>'})+'</w:pPr><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:sz w:val="'+$size+'"/><w:color w:val="'+$color+'"/>'+$(if($bold){'<w:b/>'})+'</w:rPr></w:style>'
 [void]$styles.Append($xml)
}
Style 'Normal' 'Normal' 22 '18324A' 0 120 300
Style 'Title' 'Title' 52 '0B2545' 0 160 280 $true -1 $true
Style 'Heading1' 'heading 1' 32 '2E74B5' 360 200 300 $true 0 $true
Style 'Heading2' 'heading 2' 26 '2E74B5' 280 140 300 $true 1 $true
Style 'Heading3' 'heading 3' 24 '1F4D78' 200 100 300 $true 2 $true
Style 'TableText' 'Table Reference Text' 19 '18324A' 0 60 270
Style 'TableHeader' 'Table Reference Header' 19 '18324A' 0 60 270 $true
Style 'TableGap' 'Table Gap' 8 '18324A' 80 80 240
Style 'Code' 'Code Reference' 16 '18324A' 0 20 240
Style 'Figure' 'Figure' 20 '18324A' 100 80 240 $false -1 $true 'center'
Style 'Caption' 'Caption' 20 '54718B' 80 120 240 $false -1 $false 'center'
Style 'TOC1' 'toc 1' 20 '1F4D78' 0 60 260
Style 'ListParagraph' 'List Paragraph' 22 '18324A' 0 80 300
Style 'Header' 'Header' 18 '54718B' 0 0 240
Style 'Footer' 'Footer' 18 '54718B' 0 0 240 $false -1 $false 'right'
[void]$styles.Append('</w:styles>');Write-Utf 'word\styles.xml' $styles.ToString()
Write-Utf 'word\numbering.xml' '<?xml version="1.0"?><w:numbering xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:abstractNum w:abstractNumId="0"><w:multiLevelType w:val="singleLevel"/><w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="decimal"/><w:lvlText w:val="%1."/><w:lvlJc w:val="left"/><w:pPr><w:tabs><w:tab w:val="num" w:pos="540"/></w:tabs><w:ind w:left="540" w:hanging="271"/><w:spacing w:after="80" w:line="300" w:lineRule="auto"/></w:pPr></w:lvl></w:abstractNum><w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num></w:numbering>'
Write-Utf 'word\settings.xml' '<?xml version="1.0"?><w:settings xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:defaultTabStop w:val="720"/><w:compat><w:compatSetting w:name="compatibilityMode" w:uri="http://schemas.microsoft.com/office/word" w:val="15"/></w:compat></w:settings>'
Write-Utf 'word\header1.xml' ('<?xml version="1.0"?><w:hdr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'+(P 'HF RULE-BASED CDSS | SRS / SDD | v1.0' 'Header')+'</w:hdr>')
Write-Utf 'word\footer1.xml' '<?xml version="1.0"?><w:ftr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:p><w:pPr><w:pStyle w:val="Footer"/></w:pPr><w:r><w:t>22/11/2026 | </w:t></w:r><w:fldSimple w:instr="PAGE"/></w:p></w:ftr>'
Write-Utf 'word\_rels\document.xml.rels' ('<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'+($rels -join '')+'</Relationships>')
Write-Utf '_rels\.rels' '<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/></Relationships>'
Write-Utf 'docProps\core.xml' '<?xml version="1.0"?><cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"><dc:title>HF CDSS System Analysis and Design</dc:title><dc:creator>System Design</dc:creator><dc:description>Design specification, synthetic examples only</dc:description></cp:coreProperties>'
Write-Utf '[Content_Types].xml' '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/><Override PartName="/word/numbering.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml"/><Override PartName="/word/settings.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml"/><Override PartName="/word/header1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/><Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/><Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/></Types>'
$target=Join-Path $out 'Phan_tich_thiet_ke_he_thong.docx'
if(Test-Path -LiteralPath $target){Remove-Item -LiteralPath $target}
$zipStream=[IO.File]::Create($target)
$archive=[IO.Compression.ZipArchive]::new($zipStream,[IO.Compression.ZipArchiveMode]::Create,$false)
try {
 foreach($file in Get-ChildItem -LiteralPath $stage -File -Recurse) {
  $name=$file.FullName.Substring($stage.Length+1).Replace('\','/')
  $entry=$archive.CreateEntry($name,[IO.Compression.CompressionLevel]::Optimal)
  $dest=$entry.Open();$src=[IO.File]::OpenRead($file.FullName)
  try {$src.CopyTo($dest)} finally {$src.Dispose();$dest.Dispose()}
 }
} finally {$archive.Dispose();$zipStream.Dispose()}
Write-Output ('DOCX='+$target)
Write-Output ('FIGURES='+$drawings.Count)
