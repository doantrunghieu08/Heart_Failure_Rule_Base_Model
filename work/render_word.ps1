$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$root='D:\Heart_Failure_Rule_Base_Model'
$qa=Join-Path $root 'work\qa'
New-Item -ItemType Directory -Force -Path $qa|Out-Null
$word=$null;$doc=$null
try {
 $word=New-Object -ComObject Word.Application
 $word.Visible=$false
 $word.DisplayAlerts=0
 $doc=$word.Documents.Open((Join-Path $root 'deliverables\Thiet_ke_he_thong_suy_tim\Phan_tich_thiet_ke_he_thong.docx'),$false,$true)
 $doc.ActiveWindow.View.Type=3
 $doc.Fields.Update()|Out-Null
 $doc.Repaginate()
 $pages=$doc.ComputeStatistics(2)
 Write-Output ('PAGES='+$pages)
 $doc.ExportAsFixedFormat((Join-Path $qa 'report.pdf'),17)
 Write-Output 'PDF_RENDERED'
 $pageCollection=$doc.ActiveWindow.Panes.Item(1).Pages
 Write-Output ('PAGE_COLLECTION='+$pageCollection.Count)
 for($i=1;$i -le $pages;$i++) {
  $page=$pageCollection.Item($i)
  [byte[]]$bits=$page.EnhMetaFileBits
  $stream=[IO.MemoryStream]::new($bits,$false)
  $img=[Drawing.Image]::FromStream($stream)
  $width=1275;$height=[int]($width*$img.Height/$img.Width)
  $bmp=[Drawing.Bitmap]::new($width,$height)
  $g=[Drawing.Graphics]::FromImage($bmp);$g.Clear([Drawing.Color]::White);$g.DrawImage($img,0,0,$width,$height)
  $bmp.Save((Join-Path $qa ('page-'+$i.ToString('00')+'.png')),[Drawing.Imaging.ImageFormat]::Png)
  $g.Dispose();$bmp.Dispose();$img.Dispose();$stream.Dispose()
 }
 Write-Output 'ALL_PAGES_RENDERED'
} finally {
 if($doc){$doc.Close(0);[Runtime.InteropServices.Marshal]::ReleaseComObject($doc)|Out-Null}
 if($word){$word.Quit();[Runtime.InteropServices.Marshal]::ReleaseComObject($word)|Out-Null}
}
