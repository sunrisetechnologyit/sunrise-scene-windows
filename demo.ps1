# PROVA 2 (2026-12-06): Windows di GitHub Actions (in inglese) -> registrazione dello schermo + REGISTRO degli eventi (mouse, clic, zoom).
# La freccia del mouse non si vede nella registrazione di questo Windows: la disegna poi post.py usando eventi.csv (posizioni e clic al millisecondo),
# che usa anche gli stessi eventi per lo zoom sulla parte di cui si parla.
$ErrorActionPreference = "Continue"
# utente 2026-12-13: 'i passaggi un pochino piu' lenti': tutte le pause (anche i passi del mouse) durano 1,25 volte
$PIANO = 1.25
function Start-Sleep { param([Parameter(Position = 0)][double]$Seconds = 0, [Alias('m')][int]$Milliseconds = 0)
  Microsoft.PowerShell.Utility\Start-Sleep -Milliseconds ([int](($Seconds * 1000 + $Milliseconds) * $PIANO)) }
New-Item -ItemType Directory -Force out | Out-Null
$ev = New-Object System.Collections.Generic.List[string]
function Ms { [long]([DateTime]::UtcNow.Ticks / 10000) }
function Ev($tipo, $a = 0, $b = 0, $c = 0) { $ev.Add(("{0},{1},{2},{3},{4}" -f (Ms), $tipo, [int]$a, [int]$b, [int]$c)) }
function Log($t) { $r = "[{0}] {1}" -f (Get-Date -Format "HH:mm:ss"), $t; Write-Host $r; Add-Content -Path out\log.txt -Value $r -Encoding UTF8 }

Add-Type -AssemblyName System.Windows.Forms, System.Drawing, UIAutomationClient, UIAutomationTypes
Add-Type @"
using System; using System.Runtime.InteropServices;
public struct POINT { public int X, Y; }
[StructLayout(LayoutKind.Sequential, CharSet=CharSet.Ansi)]
public struct DEVMODE {
 [MarshalAs(UnmanagedType.ByValTStr, SizeConst=32)] public string dmDeviceName;
 public short dmSpecVersion, dmDriverVersion, dmSize, dmDriverExtra; public int dmFields;
 public int dmPositionX, dmPositionY, dmDisplayOrientation, dmDisplayFixedOutput;
 public short dmColor, dmDuplex, dmYResolution, dmTTOption, dmCollate;
 [MarshalAs(UnmanagedType.ByValTStr, SizeConst=32)] public string dmFormName;
 public short dmLogPixels;
 public int dmBitsPerPel, dmPelsWidth, dmPelsHeight, dmDisplayFlags, dmDisplayFrequency, dmICMMethod, dmICMIntent, dmMediaType, dmDitherType, dmReserved1, dmReserved2, dmPanningWidth, dmPanningHeight;
}
public class Mx {
 [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
 [DllImport("user32.dll")] public static extern bool GetCursorPos(out POINT p);
 [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint dx, uint dy, uint d, UIntPtr e);
 [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
 [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr a, int x, int y, int cx, int cy, uint f);
 [DllImport("user32.dll")] public static extern int GetSystemMetrics(int i);
 [DllImport("user32.dll")] public static extern bool SystemParametersInfo(uint a, uint b, IntPtr c, uint d);
 [DllImport("user32.dll", CharSet=CharSet.Ansi)] public static extern bool EnumDisplaySettings(string dev, int mode, ref DEVMODE dm);
 [DllImport("user32.dll", CharSet=CharSet.Ansi)] public static extern int ChangeDisplaySettings(ref DEVMODE dm, int flags);
}
"@
[Mx]::SetProcessDPIAware() | Out-Null
[Mx]::SystemParametersInfo(0x25, 1, [IntPtr]::Zero, 3) | Out-Null   # le finestre mostrano il contenuto mentre si trascinano (niente solo rettangolo)
function SW { [Mx]::GetSystemMetrics(0) }
function SH { [Mx]::GetSystemMetrics(1) }
function Foto($nome) {
  try { $b = New-Object Drawing.Bitmap (SW), (SH); $g = [Drawing.Graphics]::FromImage($b); $g.CopyFromScreen(0, 0, 0, 0, $b.Size); $b.Save("out\$nome.png"); $g.Dispose(); $b.Dispose() } catch { Log "foto $nome non riuscita: $_" }
}
Log "SISTEMA: $((Get-CimInstance Win32_OperatingSystem).Caption) | schermo $(SW)x$(SH)"

# ---------- risoluzione piu' alta possibile (serve per ingrandire senza perdere nitidezza) ----------
foreach ($res in @(@(1280, 720), @(1366, 768), @(1920, 1080))) {   # risoluzione BASSA: menu, icone e testo di Windows risultano piu' grandi nel video (scelta dell'utente 2026-12-06); mai oltre Full HD
  try {
    $dm = New-Object DEVMODE; $dm.dmSize = [Runtime.InteropServices.Marshal]::SizeOf($dm)
    [Mx]::EnumDisplaySettings($null, -1, [ref]$dm) | Out-Null
    $dm.dmPelsWidth = $res[0]; $dm.dmPelsHeight = $res[1]; $dm.dmFields = 0x80000 -bor 0x100000
    $cod = [Mx]::ChangeDisplaySettings([ref]$dm, 0); Start-Sleep 3
    Log "Risoluzione $($res[0])x$($res[1]) -> codice $cod | ora $(SW)x$(SH)"
    if ((SW) -eq $res[0]) { break }
  } catch { Log "Risoluzione: $_" }
}
$SW = SW; $SH = SH; $k = $SW / 1920.0

# ---------- strumenti ----------
function Pos { $p = New-Object POINT; [Mx]::GetCursorPos([ref]$p) | Out-Null; return $p }
function Muovi($x, $y, $ms = 900) {
  $p = Pos; $dx = $x - $p.X; $dy = $y - $p.Y; $passi = [Math]::Max(12, [int]($ms / 16)); $curva = (Get-Random -Minimum -40 -Maximum 40) * $k
  for ($i = 1; $i -le $passi; $i++) {
    $t = $i / $passi; $e = $t * $t * (3 - 2 * $t)
    $nx = [int]($p.X + $dx * $e + $curva * [Math]::Sin([Math]::PI * $e)); $ny = [int]($p.Y + $dy * $e)
    [Mx]::SetCursorPos($nx, $ny) | Out-Null; Ev "p" $nx $ny; Start-Sleep -Milliseconds 16
  }
  [Mx]::SetCursorPos($x, $y) | Out-Null; Ev "p" $x $y; Start-Sleep -Milliseconds 250
}
function Premi($destro = $false) { $p = Pos; Ev "clic" $p.X $p.Y ([int]$destro); if ($destro) { [Mx]::mouse_event(8,0,0,0,[UIntPtr]::Zero) } else { [Mx]::mouse_event(2,0,0,0,[UIntPtr]::Zero) } }
function Rilascia($destro = $false) { if ($destro) { [Mx]::mouse_event(16,0,0,0,[UIntPtr]::Zero) } else { [Mx]::mouse_event(4,0,0,0,[UIntPtr]::Zero) } }
function ClicS { Premi $false; Start-Sleep -m 90; Rilascia $false; Start-Sleep -m 500 }
function ClicD { Premi $true; Start-Sleep -m 90; Rilascia $true; Start-Sleep -m 900 }
function Zoom($cx, $cy, $w) { ChiudiAvvisi; $largo = 1.0; if ($env:LARGO) { $largo = [double]::Parse($env:LARGO, [Globalization.CultureInfo]::InvariantCulture) }; Ev "zoom" $cx $cy ([Math]::Min($w * $largo, $SW)) }
function ZoomTutto { Ev "zoom" ($SW / 2) ($SH / 2) $SW }
function ZoomEl($rect, $margine = 1.12) { $w = [Math]::Max($rect.Width * $margine, $rect.Height * $margine * 16 / 9); Zoom ($rect.X + $rect.Width / 2) ($rect.Y + $rect.Height / 2) $w }
function Radice { [Windows.Automation.AutomationElement]::RootElement }
function Cerca($radice, [string[]]$nomi, $secondi = 8) {
  $fine = (Get-Date).AddSeconds($secondi)
  do {
    foreach ($n in $nomi) {
      $c = New-Object Windows.Automation.PropertyCondition([Windows.Automation.AutomationElement]::NameProperty, $n)
      $e = $radice.FindFirst([Windows.Automation.TreeScope]::Descendants, $c); if ($e) { return $e }
    }
    Start-Sleep -Milliseconds 300
  } while ((Get-Date) -lt $fine)
  return $null
}
function CercaId($radice, [string]$id) { $c = New-Object Windows.Automation.PropertyCondition([Windows.Automation.AutomationElement]::AutomationIdProperty, $id); return $radice.FindFirst([Windows.Automation.TreeScope]::Descendants, $c) }
function ChiudiAvvisi {   # avvisi di Windows sulla memoria virtuale ("System Properties", "Performance Options"): si chiudono con la finestra stessa; se restano, col loro processo (mai explorer)
  try {
    foreach ($nome in @("System Properties", "Performance Options")) {
      $w = (Radice).FindFirst([Windows.Automation.TreeScope]::Children, (New-Object Windows.Automation.PropertyCondition([Windows.Automation.AutomationElement]::NameProperty, $nome)))
      if (-not $w) { continue }
      $pid_ = $w.Current.ProcessId
      try { $w.GetCurrentPattern([Windows.Automation.WindowPattern]::Pattern).Close() } catch { $bo = $w.FindFirst([Windows.Automation.TreeScope]::Descendants, (New-Object Windows.Automation.PropertyCondition([Windows.Automation.AutomationElement]::NameProperty, "OK"))); if ($bo) { try { $bo.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke() } catch {} } }
      Start-Sleep -m 500
      $w2 = (Radice).FindFirst([Windows.Automation.TreeScope]::Children, (New-Object Windows.Automation.PropertyCondition([Windows.Automation.AutomationElement]::NameProperty, $nome)))
      if ($w2) { $pr = Get-Process -Id $pid_ -ErrorAction SilentlyContinue; Log "Avviso '$nome' ancora aperto (processo $($pr.ProcessName))"; if ($pr -and $pr.ProcessName -notin @("explorer", "dwm", "winlogon", "csrss")) { Stop-Process -Id $pr.Id -Force -ErrorAction SilentlyContinue } } else { Log "Avviso '$nome' chiuso" }
    }
  } catch { Log "ChiudiAvvisi: $_" }
}
function ElencoFinestre { try { (Radice).FindAll([Windows.Automation.TreeScope]::Children, [Windows.Automation.Condition]::TrueCondition) | ForEach-Object { Log ("  finestra: '{0}' classe {1} pid {2}" -f $_.Current.Name, $_.Current.ClassName, $_.Current.ProcessId) } } catch {} }
function ApriEsplora {   # apre Esplora file su Documenti nella posizione solita e ne ritorna l'elemento
  Start-Process explorer.exe (Join-Path $env:USERPROFILE "Documents"); Start-Sleep 3.5
  $w = (Radice).FindFirst([Windows.Automation.TreeScope]::Children, (New-Object Windows.Automation.PropertyCondition([Windows.Automation.AutomationElement]::ClassNameProperty, "CabinetWClass")))
  if ($w) { [Mx]::SetWindowPos([IntPtr]$w.Current.NativeWindowHandle, [IntPtr]::Zero, [int]($SW * 0.14), [int]($SH * 0.12), [int]($SW * 0.52), [int]($SH * 0.62), 0x44) | Out-Null; Start-Sleep 1.0 }
  return $w
}
function Centro($el) { $r = $el.Current.BoundingRectangle; return @([int]($r.X + $r.Width / 2), [int]($r.Y + $r.Height / 2)) }
function VaiEClicca($el, $destro = $false) { ChiudiAvvisi; $c = Centro $el; Muovi $c[0] $c[1]; if ($destro) { ClicD } else { ClicS } }
function Scrivi($testo) { foreach ($ch in $testo.ToCharArray()) { [Windows.Forms.SendKeys]::SendWait($(if ("+^%~(){}[]".Contains($ch)) { "{$ch}" } else { "$ch" })); Start-Sleep -Milliseconds 130 } }
function Ciak {   # lampo bianco a schermo intero: nel video indica l'istante esatto, per allineare gli eventi
  $f = New-Object Windows.Forms.Form; $f.FormBorderStyle = 'None'; $f.WindowState = 'Maximized'; $f.BackColor = 'White'; $f.TopMost = $true
  $f.Show(); [Windows.Forms.Application]::DoEvents(); Ev "ciak"; Start-Sleep -m 500; $f.Close(); [Windows.Forms.Application]::DoEvents(); Start-Sleep -m 700
}

# ---------- registrazione ----------
$ffmpeg = $null
try { choco install ffmpeg -y --no-progress 2>&1 | Out-Null; $ffmpeg = (Get-Command ffmpeg -ErrorAction SilentlyContinue).Source; if (-not $ffmpeg) { $ffmpeg = "C:\ProgramData\chocolatey\bin\ffmpeg.exe" }; Log "ffmpeg: $ffmpeg" } catch { Log "ffmpeg: $_" }
# riscaldamento (non registrato): il primo menu e la prima finestra di Windows sono lenti; cosi' nella registrazione vera rispondono subito
try {
  Start-Process explorer.exe (Join-Path $env:USERPROFILE "Documents"); Start-Sleep 4
  $fw = (Radice).FindFirst([Windows.Automation.TreeScope]::Children, (New-Object Windows.Automation.PropertyCondition([Windows.Automation.AutomationElement]::ClassNameProperty, "CabinetWClass")))
  if ($fw) {
    [Mx]::SetWindowPos([IntPtr]$fw.Current.NativeWindowHandle, [IntPtr]::Zero, [int]($SW * 0.14), [int]($SH * 0.12), [int]($SW * 0.52), [int]($SH * 0.62), 0x44) | Out-Null; Start-Sleep 1.5
    Muovi ([int]($SW * (0.14 + 0.52 * 0.6))) ([int]($SH * (0.12 + 0.62 * 0.6))) 500; ClicD
    $nn = Cerca (Radice) @("New", "Nuovo") 5; if ($nn) { VaiEClicca $nn; Start-Sleep 1 }
    [Windows.Forms.SendKeys]::SendWait("{ESC}"); Start-Sleep -m 400; [Windows.Forms.SendKeys]::SendWait("{ESC}"); Start-Sleep -m 600
    try { $fw.GetCurrentPattern([Windows.Automation.WindowPattern]::Pattern).Close() } catch { Log "chiusura riscaldamento: $_" }
    Start-Sleep 1.5
  }
  Log "Riscaldamento fatto"
} catch { Log "Riscaldamento: $_" }
ChiudiAvvisi; ElencoFinestre
# tutto a icona: sparisce la finestra nera del servizio di GitHub
try { (New-Object -ComObject Shell.Application).MinimizeAll(); Start-Sleep 2; Log "Finestre ridotte a icona" } catch { Log "MinimizeAll: $_" }
Muovi ([int]($SW * 0.5)) ([int]($SH * 0.5)) 300
$rec = $null
if ($ffmpeg -and (Test-Path $ffmpeg)) {
  $psi = New-Object Diagnostics.ProcessStartInfo; $psi.FileName = $ffmpeg; $psi.UseShellExecute = $false; $psi.RedirectStandardInput = $true
  $psi.Arguments = "-y -loglevel error -f gdigrab -framerate 30 -draw_mouse 0 -i desktop -c:v libx264 -preset ultrafast -crf 18 -pix_fmt yuv420p `"$((Resolve-Path out).Path)\demo.mp4`""
  $rec = [Diagnostics.Process]::Start($psi); Start-Sleep 3; Log "Registrazione avviata"
}
Ev "schermo" $SW $SH 0
ChiudiAvvisi
Ciak
Foto "00_desktop"

# ---------- la dimostrazione ----------
if ($env:AZIONI) { . "$PSScriptRoot\azioni.ps1" } else {   # azioni generiche decise nello storyboard; senza, le dimostrazioni fisse qui sotto
# Regola di sincronia: lo zoom IN parte quando il mouse comincia a muoversi verso il bersaglio; lo zoom OUT subito dopo il risultato visibile.
if ($env:SOLO -ne "nuove") {   # SOLO=nuove: si rifanno solo le scene 10-14 (Blocco Note e Esplora file); le scene 6 e 9 restano quelle gia' registrate
try {
  Start-Sleep 1
  Start-Process explorer.exe (Join-Path $env:USERPROFILE "Documents"); Start-Sleep 4
  $finestra = (Radice).FindFirst([Windows.Automation.TreeScope]::Children, (New-Object Windows.Automation.PropertyCondition([Windows.Automation.AutomationElement]::ClassNameProperty, "CabinetWClass")))
  if (-not $finestra) { throw "finestra di Esplora file non trovata" }
  $h = [IntPtr]$finestra.Current.NativeWindowHandle
  [Mx]::SetWindowPos($h, [IntPtr]::Zero, [int]($SW * 0.14), [int]($SH * 0.12), [int]($SW * 0.52), [int]($SH * 0.62), 0x44) | Out-Null; Start-Sleep 1.2
  Log "Esplora file aperto: '$($finestra.Current.Name)'"
  Ev "scena" 6
  Zoom ($SW * 0.40) ($SH * 0.43) ($SW * 0.62); Start-Sleep 1.6; Foto "01_esplora"

  # clic destro su spazio vuoto -> New -> Folder (zoom sul punto del menu, parte insieme al mouse)
  $r = $finestra.Current.BoundingRectangle
  $px = [int]($r.X + $r.Width * 0.6); $py = [int]($r.Y + $r.Height * 0.6)
  Ev "passo" 1
  Zoom ($px + 150 * $k) ($py + 120 * $k) (620 * $k)
  Muovi $px $py 1000; ClicD; Foto "02_menu"
  $nuovo = Cerca (Radice) @("New", "Nuovo") 6
  if ($nuovo) {
    VaiEClicca $nuovo; Start-Sleep 0.8; Foto "03_sottomenu"
    $cartella = Cerca (Radice) @("Folder", "Cartella") 6
    if ($cartella) {
      $rw = $finestra.Current.BoundingRectangle
      Muovi ([int](Centro $cartella)[0]) ([int](Centro $cartella)[1]) 700; ClicS
      Zoom ($rw.X + $rw.Width * 0.45) ($rw.Y + $rw.Height * 0.32) ($rw.Width * 1.0)
      Muovi ([int]($rw.X + $rw.Width * 0.30)) ([int]($rw.Y + $rw.Height * 0.52)) 800; Start-Sleep 0.5   # il mouse va verso la nuova cartella (cosi' resta nell'inquadratura)
      Scrivi "Lezione 1"; [Windows.Forms.SendKeys]::SendWait("{ENTER}"); Start-Sleep 1.2; Log "Cartella creata"
    } else { Log "voce Folder non trovata" }
  } else { Log "voce New non trovata" }
  Foto "04_cartella"

  # rinomina: clic destro sulla cartella -> Rename (altrimenti clic + F2); lo zoom e' gia' sulla lista
  $cartellaEl = Cerca $finestra @("Lezione 1") 5
  if ($cartellaEl) {
    Ev "passo" 2; $rc = $cartellaEl.Current.BoundingRectangle; Zoom ($rc.X + 380 * $k) ($rc.Y + 190 * $k) (900 * $k)
    VaiEClicca $cartellaEl $true; Start-Sleep 0.6; Foto "04b_menu_cartella"
    $ren = Cerca (Radice) @("Rename", "Rinomina") 4
    if ($ren) { VaiEClicca $ren } else { [Windows.Forms.SendKeys]::SendWait("{ESC}"); Start-Sleep -m 500; VaiEClicca $cartellaEl; [Windows.Forms.SendKeys]::SendWait("{F2}"); Log "Rename: uso F2" }
    Start-Sleep 0.8; [Windows.Forms.SendKeys]::SendWait("^a"); Scrivi "Appunti lezione 1"; [Windows.Forms.SendKeys]::SendWait("{ENTER}"); Start-Sleep 1.0
    Foto "04c_rinominata"; Log "Cartella rinominata"
  } else { Log "cartella 'Lezione 1' non trovata" }

  # sposta la finestra: zoom OUT subito (si vede tutto lo schermo) e il mouse parte
  Ev "scena" 9
  ZoomTutto
  Ev "passo" 1
  $r = $finestra.Current.BoundingRectangle
  Muovi ([int]($r.X + $r.Width * 0.45)) ([int]($r.Y + 18)) 1000
  Premi $false; Start-Sleep -m 250
  Muovi ([int]($r.X + $r.Width * 0.45 + 300 * $k)) ([int]($r.Y + 18 + 120 * $k)) 1200
  Rilascia $false; Start-Sleep 0.8; Foto "05_spostata"
  # ridimensiona dall'angolo in basso a destra: prima piu' piccola, poi piu' grande
  foreach ($d in @(@(-380, -220), @(520, 300))) {
    $r = $finestra.Current.BoundingRectangle
    $ax = [int]($r.X + $r.Width - 4); $ay = [int]($r.Y + $r.Height - 4)
    Muovi $ax $ay 900; Premi $false; Start-Sleep -m 250
    Muovi ($ax + $d[0] * $k) ($ay + $d[1] * $k) 1400; Rilascia $false; Start-Sleep 1.0
  }
  Foto "05b_ridimensionata"; Log "Ridimensionata: $([int]$finestra.Current.BoundingRectangle.Width)x$([int]$finestra.Current.BoundingRectangle.Height)"
  # la X chiude finestra e programma; poi si riapre per i prossimi tasti
  Ev "passo" 2
  $x = Cerca $finestra @("Close", "Chiudi") 4; if (-not $x) { $x = CercaId $finestra "Close" }
  if ($x) { $rb = $x.Current.BoundingRectangle; Zoom ($rb.X + $rb.Width / 2 - 40 * $k) ($rb.Y + 90 * $k) (820 * $k); VaiEClicca $x; ZoomTutto; Start-Sleep 1.6; Foto "09_chiusa" } else { Log "tasto X non trovato" }
  $finestra = ApriEsplora; if (-not $finestra) { throw "Esplora file non riaperto" }
  ZoomTutto; Start-Sleep 0.8
  # quadrato (tutto schermo) e di nuovo finestra: zoom sui tre tasti PRIMA di muovere il mouse, zoom OUT subito dopo il clic
  Ev "passo" 3
  foreach ($giro in 1..2) {
    $btn = Cerca $finestra @("Maximize", "Restore Down", "Restore", "Ingrandisci", "Ripristina giù") 4
    if (-not $btn) { $btn = CercaId $finestra "Maximize" }
    if ($btn) {
      $rb = $btn.Current.BoundingRectangle; Zoom ($rb.X + $rb.Width / 2 - 40 * $k) ($rb.Y + 90 * $k) (820 * $k)
      VaiEClicca $btn; ZoomTutto; Start-Sleep 1.6; Foto "06_quadrato_$giro"
    } else { Log "tasto quadrato non trovato" }
  }
  # trattino: riduci a icona; poi la barra delle applicazioni e la ripresa
  Ev "passo" 4
  $btn = Cerca $finestra @("Minimize", "Riduci a icona") 4; if (-not $btn) { $btn = CercaId $finestra "Minimize" }
  if ($btn) {
    $rb = $btn.Current.BoundingRectangle; Zoom ($rb.X + $rb.Width / 2 - 40 * $k) ($rb.Y + 90 * $k) (820 * $k)
    VaiEClicca $btn; ZoomTutto; Start-Sleep 1.4; Foto "07_ridotta"
  } else { Log "tasto trattino non trovato" }
  $barra = (Radice).FindFirst([Windows.Automation.TreeScope]::Children, (New-Object Windows.Automation.PropertyCondition([Windows.Automation.AutomationElement]::ClassNameProperty, "Shell_TrayWnd")))
  if ($barra) {
    $voci = $barra.FindAll([Windows.Automation.TreeScope]::Descendants, (New-Object Windows.Automation.PropertyCondition([Windows.Automation.AutomationElement]::ControlTypeProperty, [Windows.Automation.ControlType]::Button)))
    $esp = $null; foreach ($v in $voci) { if ($v.Current.Name -match "Explorer|Esplora") { $esp = $v; break } }
    if ($esp) { Zoom ($SW * 0.5) ($SH * 0.88) ($SW * 0.5); VaiEClicca $esp; ZoomTutto; Start-Sleep 1.6; Foto "08_ripresa" } else { Log "pulsante Explorer non trovato" }
  } else { Log "barra non trovata" }
  try { $finestra.GetCurrentPattern([Windows.Automation.WindowPattern]::Pattern).Close() } catch { Log "chiusura Esplora: $_" }
  Start-Sleep 1.0
} catch { Log "ERRORE nella dimostrazione: $_"; Foto "99_errore" }
}

# ---------- Blocco Note: cerca (11), tastiera (10), copia e incolla (12), salva (13); i "passi" servono a sincronizzare la finestra con le frasi ----------
try {
  ZoomTutto; Start-Sleep 1.2
  Ev "scena" 11
  Ev "passo" 1
  $barra = (Radice).FindFirst([Windows.Automation.TreeScope]::Children, (New-Object Windows.Automation.PropertyCondition([Windows.Automation.AutomationElement]::ClassNameProperty, "Shell_TrayWnd")))
  $lente = $null
  if ($barra) { foreach ($v in $barra.FindAll([Windows.Automation.TreeScope]::Descendants, [Windows.Automation.Condition]::TrueCondition)) { if ($v.Current.Name -match "^(Search|Cerca)") { $lente = $v; break } } }
  if ($lente) {
    Zoom ($SW * 0.5) ($SH * 0.88) ($SW * 0.5); VaiEClicca $lente; Start-Sleep 1.5
    Ev "passo" 2
    Scrivi "notepad"; Start-Sleep 1.5; Foto "10_ricerca"
    Ev "passo" 3
    [Windows.Forms.SendKeys]::SendWait("{ENTER}"); Start-Sleep 3
  } else { Log "lente non trovata: apro Blocco Note direttamente"; Start-Process notepad.exe; Start-Sleep 3 }
  $np = (Radice).FindFirst([Windows.Automation.TreeScope]::Children, (New-Object Windows.Automation.PropertyCondition([Windows.Automation.AutomationElement]::ClassNameProperty, "Notepad")))
  if (-not $np) { Start-Process notepad.exe; Start-Sleep 3; $np = (Radice).FindFirst([Windows.Automation.TreeScope]::Children, (New-Object Windows.Automation.PropertyCondition([Windows.Automation.AutomationElement]::ClassNameProperty, "Notepad"))) }
  if (-not $np) { throw "Blocco Note non trovato" }
  [Mx]::SetWindowPos([IntPtr]$np.Current.NativeWindowHandle, [IntPtr]::Zero, [int]($SW * 0.14), [int]($SH * 0.12), [int]($SW * 0.52), [int]($SH * 0.62), 0x44) | Out-Null; Start-Sleep 1.2
  $rn = $np.Current.BoundingRectangle; Log "Blocco Note aperto: $([int]$rn.Width)x$([int]$rn.Height)"
  ZoomTutto; Start-Sleep 0.8
  Zoom ($rn.X + $rn.Width * 0.5) ($rn.Y + $rn.Height * 0.4) ($rn.Width * 1.15); Start-Sleep 2.0   # foglio bianco
  Muovi ([int]($rn.X + $rn.Width * 0.4)) ([int]($rn.Y + $rn.Height * 0.4)) 900; ClicS; Foto "11_notepad"

  # TASTIERA, nell'ordine in cui lo dice la voce: cursore, maiuscole (Shift), Alt Gr (chiocciola ed euro), Backspace, Invio, Canc.
  # Lo zoom resta stretto sul testo (in alto a sinistra) cosi' le lettere si leggono anche in una finestra piccola.
  Ev "scena" 10
  Zoom ($rn.X + $rn.Width * 0.24) ($rn.Y + $rn.Height * 0.16) (660 * $k)
  Ev "passo" 1; Start-Sleep 3.0                                                                          # il cursore: la barretta lampeggiante
  Scrivi "ciao"; Start-Sleep 1.2
  Ev "passo" 2                                                                                           # Shift: maiuscole e simboli superiori
  Scrivi " "; [Windows.Forms.SendKeys]::SendWait("+m"); Start-Sleep -m 700; Scrivi "aria"; [Windows.Forms.SendKeys]::SendWait("+1"); Start-Sleep 1.5
  Ev "passo" 3                                                                                           # Alt Gr: chiocciola ed euro
  Scrivi " mail"; Start-Sleep -m 500; [Windows.Forms.SendKeys]::SendWait("@"); Start-Sleep -m 800; Scrivi "sito.it"; Start-Sleep -m 700
  Scrivi " 5 "; Set-Clipboard -Value ([string][char]0x20AC); [Windows.Forms.SendKeys]::SendWait("^v"); Start-Sleep 1.4
  Ev "passo" 4                                                                                           # Invio: a capo (la voce lo nomina prima di Backspace che cancella)
  [Windows.Forms.SendKeys]::SendWait("{ENTER}"); Start-Sleep 1.0; Scrivi "Nuova riga"; Start-Sleep 1.2
  Ev "passo" 5                                                                                           # Backspace: cancella a sinistra
  foreach ($i in 1..4) { [Windows.Forms.SendKeys]::SendWait("{BACKSPACE}"); Start-Sleep -m 420 }
  Start-Sleep 0.8
  Ev "passo" 6                                                                                           # Canc: cancella a destra
  [Windows.Forms.SendKeys]::SendWait("{HOME}"); Start-Sleep -m 600
  foreach ($i in 1..6) { [Windows.Forms.SendKeys]::SendWait("{DELETE}"); Start-Sleep -m 420 }
  Start-Sleep 1.2; Foto "12_tastiera"

  Ev "scena" 12
  ZoomTutto; Start-Sleep 0.6; Zoom ($rn.X + $rn.Width * 0.36) ($rn.Y + $rn.Height * 0.42) ($rn.Width * 0.74)     # stretto sul testo: la finestra del video e' piccola
  Ev "passo" 1
  [Windows.Forms.SendKeys]::SendWait("^{HOME}"); Start-Sleep -m 400
  $ax = [int]($rn.X + 14 * $k); $ay = [int]($rn.Y + 92 * $k)
  Muovi $ax $ay 700; Premi $false; Start-Sleep -m 200; Muovi ([int]($ax + 300 * $k)) $ay 1100; Rilascia $false; Start-Sleep 0.7; Foto "13_selezione"
  Ev "passo" 2
  Muovi ([int]($ax + 150 * $k)) ([int]($ay + 3)) 500; ClicD; Foto "14_menu_testo"
  $co = Cerca (Radice) @("Copy", "Copia") 4
  if ($co) { VaiEClicca $co } else { [Windows.Forms.SendKeys]::SendWait("{ESC}"); [Windows.Forms.SendKeys]::SendWait("^c"); Log "Copy: uso Ctrl+C" }
  Start-Sleep 0.6
  Ev "passo" 3
  [Windows.Forms.SendKeys]::SendWait("^{END}"); Start-Sleep -m 300; [Windows.Forms.SendKeys]::SendWait("{ENTER}")
  Muovi ([int]($rn.X + 120 * $k)) ([int]($rn.Y + 160 * $k)) 700; ClicS; Start-Sleep 0.5
  Ev "passo" 4
  ClicD
  $in = Cerca (Radice) @("Paste", "Incolla") 4
  if ($in) { VaiEClicca $in } else { [Windows.Forms.SendKeys]::SendWait("{ESC}"); [Windows.Forms.SendKeys]::SendWait("^v"); Log "Paste: uso Ctrl+V" }
  Start-Sleep 1.2; Foto "15_incollato"

  # SAVE: la voce dice "nel menu File in alto a sinistra troviamo due comandi" (si apre il menu e si vedono), poi 'Salva con nome', poi 'Salva'
  Ev "scena" 13
  Zoom ($rn.X + $rn.Width * 0.30) ($rn.Y + $rn.Height * 0.32) ($rn.Width * 0.80); Start-Sleep 0.8
  $mf = Cerca $np @("File") 4
  Ev "passo" 1
  if ($mf) { VaiEClicca $mf; Start-Sleep 2.8; Foto "16a_menu_file" } else { Log "menu File non trovato" }
  Ev "passo" 2
  $sa = Cerca (Radice) @("Save as", "Save As", "Save as...", "Save As...", ([string]"Save as" + [char]0x2026), ([string]"Save As" + [char]0x2026), "Salva con nome", "Salva con nome...") 4
  if ($sa) { VaiEClicca $sa } else { [Windows.Forms.SendKeys]::SendWait("{ESC}"); Start-Sleep -m 500; [Windows.Forms.SendKeys]::SendWait("^+s"); Log "Save as non trovato nel menu: uso Ctrl+Maiusc+S"; Log ("voci del menu: " + (((Radice).FindAll([Windows.Automation.TreeScope]::Descendants, (New-Object Windows.Automation.PropertyCondition([Windows.Automation.AutomationElement]::ControlTypeProperty, [Windows.Automation.ControlType]::MenuItem))) | ForEach-Object { $_.Current.Name }) -join " | ")) }
  Start-Sleep 2.2; Foto "16_salva_con_nome"
  $dlg = (Radice).FindFirst([Windows.Automation.TreeScope]::Descendants, (New-Object Windows.Automation.PropertyCondition([Windows.Automation.AutomationElement]::ClassNameProperty, "#32770")))
  if ($dlg) { $rd = $dlg.Current.BoundingRectangle; Zoom ($rd.X + $rd.Width / 2) ($rd.Y + $rd.Height / 2) ([Math]::Max($rd.Width * 1.15, 900 * $k)); Start-Sleep 1.0 }
  Scrivi "Appunti lezione 1"; Start-Sleep 0.8; Foto "17_nome"
  [Windows.Forms.SendKeys]::SendWait("{ENTER}"); Start-Sleep 1.8; Foto "18_salvato"
  Zoom ($rn.X + $rn.Width * 0.30) ($rn.Y + $rn.Height * 0.32) ($rn.Width * 0.80); Start-Sleep 0.8
  Ev "passo" 3                                                                                           # 'Salva': aggiorna le modifiche (dal menu File)
  [Windows.Forms.SendKeys]::SendWait("^{END}"); Start-Sleep -m 300; Scrivi " Fine."; Start-Sleep 0.8
  $mf = Cerca $np @("File") 4
  if ($mf) { VaiEClicca $mf; Start-Sleep 1.5; $sv = Cerca (Radice) @("Save", "Salva") 3; if ($sv) { VaiEClicca $sv } else { [Windows.Forms.SendKeys]::SendWait("{ESC}"); [Windows.Forms.SendKeys]::SendWait("^s") } } else { [Windows.Forms.SendKeys]::SendWait("^s") }
  Start-Sleep 1.6; Foto "19_salva"
  ZoomTutto; Start-Sleep 1.0
  $xn = Cerca $np @("Close", "Chiudi") 4; if (-not $xn) { $xn = CercaId $np "Close" }
  if ($xn) { VaiEClicca $xn; Start-Sleep 1.2 } else { Log "X di Blocco Note non trovata" }
} catch { Log "ERRORE in Blocco Note: $_"; Foto "98_errore_notepad" }

# ---------- ESPLORA FILE (clip 14): dalla barra in basso, nuova cartella, rinomina, menu Visualizza ----------
try {
  Start-Sleep 1.0; ZoomTutto
  Ev "scena" 14
  Start-Sleep 0.8
  $barra = (Radice).FindFirst([Windows.Automation.TreeScope]::Children, (New-Object Windows.Automation.PropertyCondition([Windows.Automation.AutomationElement]::ClassNameProperty, "Shell_TrayWnd")))
  $esp = $null
  if ($barra) { foreach ($v in $barra.FindAll([Windows.Automation.TreeScope]::Descendants, (New-Object Windows.Automation.PropertyCondition([Windows.Automation.AutomationElement]::ControlTypeProperty, [Windows.Automation.ControlType]::Button)))) { if ($v.Current.Name -match "Explorer|Esplora") { $esp = $v; break } } }
  $ce = Centro $esp
  Muovi ([int]$ce[0]) ([int]$ce[1]) 1300                                                                 # il mouse individua Esplora file nella barra in basso
  Ev "passo" 1; ClicS; Start-Sleep 3.2
  $f14 = (Radice).FindFirst([Windows.Automation.TreeScope]::Children, (New-Object Windows.Automation.PropertyCondition([Windows.Automation.AutomationElement]::ClassNameProperty, "CabinetWClass")))
  if (-not $f14) { throw "Esplora file non aperto dal clic sulla barra" }
  [Mx]::SetWindowPos([IntPtr]$f14.Current.NativeWindowHandle, [IntPtr]::Zero, [int]($SW * 0.10), [int]($SH * 0.10), [int]($SW * 0.80), [int]($SH * 0.74), 0x44) | Out-Null; Start-Sleep 1.0   # larga: cosi' il pulsante View resta visibile
  $dc = Cerca $f14 @("Documents", "Documenti") 4; if ($dc) { Zoom ($SW * 0.50) ($SH * 0.47) ($SW * 0.84); VaiEClicca $dc; Start-Sleep 1.2 }
  Foto "20_esplora_aperto"
  # nuova cartella: clic destro su spazio vuoto -> New -> Folder
  $r = $f14.Current.BoundingRectangle; $px = [int]($r.X + $r.Width * 0.6); $py = [int]($r.Y + $r.Height * 0.62)
  Ev "passo" 2
  Zoom ($px + 150 * $k) ($py + 120 * $k) (620 * $k)
  Muovi $px $py 800; ClicD
  $nuovo = Cerca (Radice) @("New", "Nuovo") 5
  if ($nuovo) {
    VaiEClicca $nuovo; Start-Sleep 0.6
    $cartella = Cerca (Radice) @("Folder", "Cartella") 5
    if ($cartella) { Muovi ([int](Centro $cartella)[0]) ([int](Centro $cartella)[1]) 600; ClicS; Zoom ($r.X + $r.Width * 0.45) ($r.Y + $r.Height * 0.35) ($r.Width * 1.0); Scrivi "Lezione 1"; [Windows.Forms.SendKeys]::SendWait("{ENTER}"); Start-Sleep 1.0 }
  } else { Log "voce New non trovata (scena 14)" }
  # rinomina: clic destro sulla cartella -> Rename
  $ce2 = Cerca $f14 @("Lezione 1") 4
  Ev "passo" 3
  if ($ce2) {
    $rc = $ce2.Current.BoundingRectangle; Zoom ($rc.X + 380 * $k) ($rc.Y + 190 * $k) (900 * $k)
    VaiEClicca $ce2 $true; Start-Sleep 0.4
    $ren = Cerca (Radice) @("Rename", "Rinomina") 4
    if ($ren) { VaiEClicca $ren } else { [Windows.Forms.SendKeys]::SendWait("{ESC}"); VaiEClicca $ce2; [Windows.Forms.SendKeys]::SendWait("{F2}") }
    Start-Sleep 0.6; [Windows.Forms.SendKeys]::SendWait("^a"); Scrivi "Appunti lezione 1"; [Windows.Forms.SendKeys]::SendWait("{ENTER}"); Start-Sleep 1.0
  } else { Log "cartella 'Lezione 1' non trovata (scena 14)" }
  # menu Visualizza: si apre, si vede l'elenco, si sceglie 'Large icons' e poi 'Details'
  $r = $f14.Current.BoundingRectangle
  Zoom ($r.X + $r.Width * 0.62) ($r.Y + $r.Height * 0.34) ($r.Width * 0.85)
  Ev "passo" 4
  foreach ($voce in @(@("Large icons", "Icone grandi"), @("Details", "Dettagli"))) {
    $vw = Cerca $f14 @("View", "Visualizza") 4
    if ($vw) { VaiEClicca $vw; Start-Sleep 1.6; $it = Cerca (Radice) @($voce[0], $voce[1]) 4; if ($it) { VaiEClicca $it; Start-Sleep 1.8 } else { [Windows.Forms.SendKeys]::SendWait("{ESC}"); Log "voce $($voce[0]) non trovata" } } else { Log "menu View non trovato" }
  }
  Foto "21_visualizza"
  try { $f14.GetCurrentPattern([Windows.Automation.WindowPattern]::Pattern).Close() } catch { Log "chiusura Esplora (14): $_" }
  Start-Sleep 1.0
} catch { Log "ERRORE in Esplora file (14): $_"; Foto "97_errore_esplora14" }

}

# ---------- fine ----------
Start-Sleep 1; Ev "fine"
if ($rec) { try { $rec.StandardInput.WriteLine("q"); $rec.WaitForExit(30000) | Out-Null; Log "Registrazione chiusa" } catch { Log "chiusura registrazione: $_" } }
$ev | Set-Content -Path out\eventi.csv -Encoding ASCII
Get-ChildItem out | ForEach-Object { Log ("  out\{0}  {1:N0} KB" -f $_.Name, ($_.Length / 1KB)) }
