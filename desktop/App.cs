using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Net.Http;
using System.Reflection;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

[assembly: AssemblyTitle("RadarCoin")]
[assembly: AssemblyProduct("MEME RADAR")]
[assembly: AssemblyCompany("RadarCoin — radarcoin.app")]
[assembly: AssemblyDescription("MEME RADAR for Windows (radarcoin.app)")]
[assembly: AssemblyCopyright("Copyright © 2026 RadarCoin")]
[assembly: AssemblyVersion("1.2.4.0")]
[assembly: AssemblyFileVersion("1.2.4.0")]

internal sealed class RadarWindow : Form
{
    private readonly string data;
    private readonly string exports;
    private readonly WebView2 web;
    private readonly Label loading;
    private readonly ToolStripStatusLabel status;
    private static readonly Regex ExportRoute = new Regex(
        "^/informe/(?<id>[0-9a-f-]{36})/exportar/(?<format>json|csv)$", RegexOptions.CultureInvariant);
    private static readonly HttpClient LocalHttp = new HttpClient(new HttpClientHandler {
        AllowAutoRedirect = false, UseProxy = false
    }) { Timeout = TimeSpan.FromSeconds(15), MaxResponseContentBufferSize = 4 * 1024 * 1024 };
    private Process server;
    private string ready;
    private Uri origin;

    internal RadarWindow(string profile)
    {
        data = profile;
        exports = Path.Combine(profile, "Exportaciones");
        Text = "MEME RADAR";
        Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        StartPosition = FormStartPosition.CenterScreen;
        Size = new Size(1180, 850);
        MinimumSize = new Size(720, 550);
        BackColor = Color.FromArgb(16, 16, 40);
        AutoScaleMode = AutoScaleMode.Dpi;
        web = new WebView2 { Dock = DockStyle.Fill, Visible = false, DefaultBackgroundColor = BackColor };
        loading = new Label {
            Dock = DockStyle.Fill, ForeColor = Color.FromArgb(113, 237, 250),
            Font = new Font("Segoe UI", 13F), TextAlign = ContentAlignment.MiddleCenter,
            Text = "Abriendo MEME RADAR…"
        };
        Controls.Add(web);
        Controls.Add(loading);
        status = new ToolStripStatusLabel { Spring = true, TextAlign = ContentAlignment.MiddleLeft };
        var exportLink = new ToolStripStatusLabel("Abrir exportaciones") { IsLink = true, LinkColor = Color.FromArgb(113, 237, 250) };
        exportLink.Click += delegate {
            try
            {
                Directory.CreateDirectory(exports);
                Process.Start(new ProcessStartInfo(exports) { UseShellExecute = true });
            }
            catch (Exception) { status.Text = "No se pudo abrir la carpeta de exportaciones."; }
        };
        var bar = new StatusStrip { BackColor = BackColor, ForeColor = Color.White, SizingGrip = false };
        bar.Items.Add(status);
        bar.Items.Add(exportLink);
        Controls.Add(bar);
        Shown += Start;
        FormClosed += delegate { StopServer(); };
    }

    private async void Start(object sender, EventArgs args)
    {
        try
        {
            Directory.CreateDirectory(data);
            string runtime = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "runtime");
            string script = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "desktop", "server.py");
            ready = Path.Combine(data, "session-" + Guid.NewGuid().ToString("N") + ".port");
            var launch = new ProcessStartInfo(Path.Combine(runtime, "pythonw.exe"), "-I -B \"" + script + "\"") {
                UseShellExecute = false, CreateNoWindow = true, WorkingDirectory = runtime
            };
            // User reports and downloads are data, never a search location for code.
            launch.EnvironmentVariables["PATH"] = runtime + ";" + Path.Combine(runtime, "DLLs")
                + ";" + Environment.SystemDirectory;
            launch.EnvironmentVariables["MEME_RADAR_DATA"] = data;
            launch.EnvironmentVariables["MEME_RADAR_READY"] = ready;
            launch.EnvironmentVariables["MEME_RADAR_PARENT"] = Process.GetCurrentProcess().Id.ToString();
            server = Process.Start(launch);

            var startup = Stopwatch.StartNew();
            while (!File.Exists(ready) && !server.HasExited && startup.ElapsedMilliseconds < 15000)
                await Task.Delay(100);
            if (IsDisposed) return;
            int port;
            if (!File.Exists(ready) || !Int32.TryParse(File.ReadAllText(ready), out port) || port < 1 || port > 65535)
                throw new InvalidOperationException("No se pudo iniciar el servicio local.");
            origin = new Uri("http://127.0.0.1:" + port + "/");

            var environment = await CoreWebView2Environment.CreateAsync(null, Path.Combine(data, "WebView2"));
            if (IsDisposed) return;
            await web.EnsureCoreWebView2Async(environment);
            if (IsDisposed) return;
            web.CoreWebView2.Settings.AreDevToolsEnabled = false;
            web.CoreWebView2.Settings.UserAgent += " MEMERadarDesktop/" + Application.ProductVersion;
            web.CoreWebView2.Settings.IsWebMessageEnabled = false;
            web.CoreWebView2.NavigationStarting += GuardNavigation;
            web.CoreWebView2.DownloadStarting += delegate(object view, CoreWebView2DownloadStartingEventArgs download) {
                download.Cancel = true;
            };
            web.CoreWebView2.NewWindowRequested += delegate(object view, CoreWebView2NewWindowRequestedEventArgs popup) {
                popup.Handled = true;
                OpenExternal(popup.Uri);
            };
            web.Source = origin;
            loading.Visible = false;
            web.Visible = true;
        }
        catch (WebView2RuntimeNotFoundException)
        {
            if (IsDisposed) return;
            if (MessageBox.Show(this, "MEME RADAR requiere Microsoft Edge WebView2 Runtime. ¿Abrir la descarga oficial?",
                    "MEME RADAR", MessageBoxButtons.YesNo, MessageBoxIcon.Information) == DialogResult.Yes)
                OpenExternal("https://developer.microsoft.com/microsoft-edge/webview2/");
            Close();
        }
        catch (Exception error)
        {
            if (IsDisposed) return;
            try { File.WriteAllText(Path.Combine(data, "inicio.log"), error.GetType().Name + Environment.NewLine); }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
            MessageBox.Show(this, "No se pudo iniciar MEME RADAR. Revisa inicio.log y servidor.log en " + data + ".",
                "MEME RADAR", MessageBoxButtons.OK, MessageBoxIcon.Error);
            Close();
        }
    }

    private async void GuardNavigation(object sender, CoreWebView2NavigationStartingEventArgs navigation)
    {
        Uri target;
        if (Uri.TryCreate(navigation.Uri, UriKind.Absolute, out target) && BelongsToApp(target))
        {
            if (target.AbsolutePath == "/acceso/en-navegador")
            {
                navigation.Cancel = true;
                if (navigation.IsUserInitiated) LaunchBrowser(new Uri(origin, "/acceso"));
                return;
            }
            var export = ExportRoute.Match(target.AbsolutePath);
            if (export.Success)
            {
                navigation.Cancel = true;
                if (navigation.IsUserInitiated) await SaveReport(target, export);
            }
            return;
        }
        navigation.Cancel = true;
        if (navigation.IsUserInitiated) OpenExternal(navigation.Uri);
    }

    private bool BelongsToApp(Uri target)
    {
        return target.Scheme == origin.Scheme && target.Host == origin.Host && target.Port == origin.Port;
    }

    private async Task SaveReport(Uri source, Match export)
    {
        status.Text = "Guardando informe…";
        try
        {
            using (var response = await LocalHttp.GetAsync(source))
            {
                response.EnsureSuccessStatusCode();
                var attachment = response.Content.Headers.ContentDisposition;
                string extension = "." + export.Groups["format"].Value;
                string id = export.Groups["id"].Value;
                string filename = attachment == null ? "" : (attachment.FileName ?? "").Trim('"');
                if (filename != "meme-radar-demo-" + id + extension && filename != "meme-radar-real-" + id + extension)
                    filename = "meme-radar-" + id + extension;
                Directory.CreateDirectory(exports);
                string path = Path.Combine(exports, filename);
                if (File.Exists(path))
                    path = Path.Combine(exports, Path.GetFileNameWithoutExtension(filename) + "-" + Guid.NewGuid().ToString("N").Substring(0, 8) + extension);
                byte[] contents = await response.Content.ReadAsByteArrayAsync();
                using (var file = new FileStream(path, FileMode.CreateNew, FileAccess.Write))
                    await file.WriteAsync(contents, 0, contents.Length);
                if (!IsDisposed) status.Text = "Guardado en Exportaciones · " + Path.GetFileName(path);
            }
        }
        catch (Exception error)
        {
            if (!(error is IOException || error is UnauthorizedAccessException
                  || error is HttpRequestException || error is TaskCanceledException)) throw;
            if (!IsDisposed) status.Text = "No se pudo guardar el informe en Exportaciones.";
        }
    }

    private static void OpenExternal(string address)
    {
        Uri target;
        if (!Uri.TryCreate(address, UriKind.Absolute, out target) || target.Scheme != Uri.UriSchemeHttps) return;
        LaunchBrowser(target);
    }

    private static void LaunchBrowser(Uri target)
    {
        try { Process.Start(new ProcessStartInfo(target.AbsoluteUri) { UseShellExecute = true }); }
        catch (System.ComponentModel.Win32Exception) { }
    }

    private void StopServer()
    {
        if (server != null)
        {
            try
            {
                if (!server.HasExited)
                {
                    server.Kill();
                    server.WaitForExit(3000);
                }
            }
            catch (InvalidOperationException) { }
            catch (System.ComponentModel.Win32Exception) { }
            server.Dispose();
        }
        if (ready != null)
        {
            try { File.Delete(ready); }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }
    }

    internal static void Run(string[] args)
    {
        string profile = args.Length == 2 && args[0] == "--profile"
            ? Path.GetFullPath(args[1])
            : Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Meme Radar", "Datos");
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        using (var mutex = new Mutex(false, "Local\\MemeRadar.Windows.1"))
        {
            bool acquired;
            try { acquired = mutex.WaitOne(0); }
            catch (AbandonedMutexException) { acquired = true; }
            if (!acquired)
            {
                MessageBox.Show("MEME RADAR ya está abierto.", "MEME RADAR");
                return;
            }
            try { Application.Run(new RadarWindow(profile)); }
            finally { mutex.ReleaseMutex(); }
        }
    }
}
