using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;
using Microsoft.Win32;

[assembly: AssemblyTitle("RadarCoin")]
[assembly: AssemblyProduct("MEME RADAR")]
[assembly: AssemblyCompany("RadarCoin — radarcoin.app")]
[assembly: AssemblyDescription("MEME RADAR installer for Windows (radarcoin.app)")]
[assembly: AssemblyCopyright("Copyright © 2026 RadarCoin")]
[assembly: AssemblyVersion("1.2.2.0")]
[assembly: AssemblyFileVersion("1.2.2.0")]

internal sealed class Installer
{
    private const string Name = "MEME RADAR";
    private const string Version = "1.2.0";
    private const string Marker = ".meme-radar-install";
    private const string Signature = "MemeRadar.Windows";
    private const string RegistryKey = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\MemeRadar.Windows";
    private readonly string target;
    private readonly string maintenance;
    private readonly bool isolated;

    private Installer(string qaRoot)
    {
        isolated = qaRoot != null;
        var local = Path.GetFullPath(qaRoot ?? Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData));
        if (!Directory.Exists(local)) throw new DirectoryNotFoundException(local);
        target = Path.Combine(local, "Programs", "Meme Radar");
        maintenance = Path.Combine(local, "Meme Radar", "Mantenimiento.exe");
    }

    private static void RemoveTree(string directory, string parent)
    {
        if (!Directory.Exists(directory)) return;
        if (!String.Equals(Path.GetDirectoryName(Path.GetFullPath(directory)), Path.GetFullPath(parent),
                StringComparison.OrdinalIgnoreCase) || (File.GetAttributes(directory) & FileAttributes.ReparsePoint) != 0)
            throw new InvalidOperationException("La ruta de mantenimiento no es válida.");
        Directory.Delete(directory, true);
    }

    private bool OwnsTarget()
    {
        var marker = Path.Combine(target, Marker);
        return Directory.Exists(target) && (File.GetAttributes(target) & FileAttributes.ReparsePoint) == 0
            && File.Exists(marker) && File.ReadAllText(marker) == Signature;
    }

    private void WithAppClosed(Action action)
    {
        using (var mutex = new Mutex(false, "Local\\MemeRadar.Windows.1"))
        {
            bool acquired;
            try { acquired = mutex.WaitOne(0); }
            catch (AbandonedMutexException) { acquired = true; }
            if (!acquired) throw new InvalidOperationException("Cierra MEME RADAR y vuelve a intentarlo.");
            try { action(); }
            finally { mutex.ReleaseMutex(); }
        }
    }

    private static string Shortcut()
    {
        return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Programs), "MEME RADAR.lnk");
    }

#if REMOVE
    private void Apply()
    {
        WithAppClosed(delegate {
            if (!OwnsTarget()) throw new InvalidOperationException("No se encontró una instalación de MEME RADAR.");
            RemoveTree(target, Path.GetDirectoryName(target));
            if (!isolated)
            {
                File.Delete(Shortcut());
                Registry.CurrentUser.DeleteSubKeyTree(RegistryKey, false);
            }
        });
    }
#else
    private static void Extract(string stage)
    {
        var prefix = Path.GetFullPath(stage) + Path.DirectorySeparatorChar;
        using (var payload = Assembly.GetExecutingAssembly().GetManifestResourceStream("RadarPayload"))
        using (var archive = new ZipArchive(payload, ZipArchiveMode.Read))
            foreach (var entry in archive.Entries)
            {
                var location = Path.GetFullPath(Path.Combine(stage, entry.FullName));
                if (!location.StartsWith(prefix, StringComparison.OrdinalIgnoreCase) || entry.Name == "")
                    throw new InvalidDataException("El instalador contiene un archivo fuera del destino.");
                Directory.CreateDirectory(Path.GetDirectoryName(location));
                using (var source = entry.Open())
                using (var destination = new FileStream(location, FileMode.CreateNew, FileAccess.Write))
                    source.CopyTo(destination);
            }
    }

    private void Register()
    {
        if (isolated) return;
        var path = Shortcut();
        Directory.CreateDirectory(Path.GetDirectoryName(path));
        dynamic shell = Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        dynamic shortcut = shell.CreateShortcut(path);
        shortcut.TargetPath = Path.Combine(target, "Meme Radar.exe");
        shortcut.WorkingDirectory = target;
        shortcut.Description = "Análisis de tokens de Solana";
        shortcut.Save();

        using (var key = Registry.CurrentUser.CreateSubKey(RegistryKey))
        {
            key.SetValue("DisplayName", Name);
            key.SetValue("DisplayVersion", Version);
            key.SetValue("DisplayIcon", Path.Combine(target, "Meme Radar.exe"));
            key.SetValue("InstallLocation", target);
            key.SetValue("UninstallString", "\"" + maintenance + "\"");
            key.SetValue("QuietUninstallString", "\"" + maintenance + "\" --silent");
            key.SetValue("NoModify", 1, RegistryValueKind.DWord);
            key.SetValue("NoRepair", 1, RegistryValueKind.DWord);
        }
    }

    private void Apply()
    {
        WithAppClosed(delegate {
            if (!Environment.Is64BitOperatingSystem) throw new InvalidOperationException("Se requiere Windows de 64 bits.");
            string parent = Path.GetDirectoryName(target);
            if (Directory.Exists(target) && !OwnsTarget())
                throw new InvalidOperationException("La carpeta de destino ya contiene otra instalación.");
            Directory.CreateDirectory(parent);
            string stage = Path.Combine(parent, ".meme-radar-stage-" + Guid.NewGuid().ToString("N"));
            string backup = Path.Combine(parent, ".meme-radar-backup-" + Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(stage);
            try
            {
                Extract(stage);
                var executable = Path.Combine(stage, "Meme Radar.exe");
                var uninstaller = Path.Combine(stage, "maintenance.exe");
                if (!File.Exists(executable) || !File.Exists(uninstaller))
                    throw new InvalidDataException("La descarga del instalador está incompleta.");
                File.WriteAllText(Path.Combine(stage, Marker), Signature);
                if (Directory.Exists(target)) Directory.Move(target, backup);
                try
                {
                    Directory.Move(stage, target);
                    Directory.CreateDirectory(Path.GetDirectoryName(maintenance));
                    File.Copy(Path.Combine(target, "maintenance.exe"), maintenance, true);
                    File.Delete(Path.Combine(target, "maintenance.exe"));
                    Register();
                }
                catch
                {
                    RemoveTree(target, parent);
                    if (Directory.Exists(backup)) Directory.Move(backup, target);
                    throw;
                }
                RemoveTree(backup, parent);
            }
            finally
            {
                RemoveTree(stage, parent);
            }
        });
    }
#endif

    private void Show()
    {
#if REMOVE
        const string action = "Desinstalar";
        const string detail = "Se quitará la aplicación. Tus informes permanecerán en este equipo.";
#else
        const string action = "Instalar";
        const string detail = "Análisis local de tokens de Solana para Windows.";
#endif
        var palette = Color.FromArgb(16, 16, 40);
        using (var window = new Form {
            Text = action + " MEME RADAR", ClientSize = new Size(480, 252), StartPosition = FormStartPosition.CenterScreen,
            MaximizeBox = false, MinimizeBox = false, FormBorderStyle = FormBorderStyle.FixedDialog, BackColor = palette,
            Font = new Font("Segoe UI", 10F), Icon = System.Drawing.Icon.ExtractAssociatedIcon(Application.ExecutablePath)
        })
        using (var logo = window.Icon.ToBitmap())
        {
            var title = new Label { Text = Name, ForeColor = Color.White, Font = new Font("Segoe UI", 22F, FontStyle.Bold),
                Location = new Point(79, 23), Size = new Size(375, 47) };
            var image = new PictureBox { Image = logo, SizeMode = PictureBoxSizeMode.Zoom,
                Location = new Point(24, 28), Size = new Size(46, 46) };
            var status = new Label { Text = detail + Environment.NewLine + target, ForeColor = Color.FromArgb(210, 205, 230),
                Location = new Point(26, 94), Size = new Size(428, 89), AutoEllipsis = true };
            var proceed = new Button { Text = action, Location = new Point(320, 192), Size = new Size(134, 36),
                BackColor = Color.FromArgb(113, 237, 250), ForeColor = palette, FlatStyle = FlatStyle.Flat };
            bool busy = false;
            window.FormClosing += delegate(object sender, FormClosingEventArgs e) { e.Cancel = busy; };
            proceed.Click += async delegate {
                busy = true;
                proceed.Enabled = false;
                status.Text = "Procesando…";
                try { await Task.Run((Action)Apply); }
                catch (Exception error)
                {
                    status.Text = error.Message;
                    proceed.Enabled = true;
                    return;
                }
                finally { busy = false; }
#if REMOVE
                window.Close();
#else
                status.Text = "MEME RADAR está instalado. Puedes abrirlo desde el menú Inicio.";
                var open = new Button { Text = "Abrir MEME RADAR", Location = proceed.Location,
                    Size = proceed.Size, BackColor = proceed.BackColor, ForeColor = palette, FlatStyle = FlatStyle.Flat };
                open.Click += delegate {
                    Process.Start(new ProcessStartInfo(Path.Combine(target, "Meme Radar.exe")) { UseShellExecute = true });
                    window.Close();
                };
                window.Controls.Remove(proceed);
                proceed.Dispose();
                window.Controls.Add(open);
                window.AcceptButton = open;
                open.Focus();
#endif
            };
            window.Controls.AddRange(new Control[] { title, image, status, proceed });
            window.AcceptButton = proceed;
            Application.Run(window);
        }
    }

    [STAThread]
    private static int Main(string[] args)
    {
        string qaRoot = null;
        bool silent = false;
        for (int index = 0; index < args.Length; index++)
        {
            if (args[index] == "--silent") silent = true;
            else if (args[index] == "--qa" && index + 1 < args.Length) qaRoot = args[++index];
            else return 2;
        }
        try
        {
            var installer = new Installer(qaRoot);
            if (silent) installer.Apply();
            else
            {
                Application.EnableVisualStyles();
                Application.SetCompatibleTextRenderingDefault(false);
                installer.Show();
            }
            return 0;
        }
        catch (Exception error)
        {
            if (!silent) MessageBox.Show(error.Message, Name, MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }
}
