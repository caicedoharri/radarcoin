using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Windows.Forms;

// Keep WebView2 references out of the entry point until we have checked the files.
internal static class VerifiedStart
{
    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool SetDefaultDllDirectories(uint flags);
    private const uint ApplicationDirectory = 0x200;
    private const uint System32 = 0x800;

    private static void VerifyDirectory(string directory, HashSet<string> expected)
    {
        foreach (string path in Directory.EnumerateFileSystemEntries(directory))
        {
            FileAttributes attributes = File.GetAttributes(path);
            if ((attributes & FileAttributes.ReparsePoint) != 0)
                throw new InvalidDataException("Unexpected file link.");
            if ((attributes & FileAttributes.Directory) != 0)
                VerifyDirectory(path, expected);
            else if (!expected.Contains(path))
                throw new InvalidDataException("Unexpected program file.");
        }
    }

    private static void VerifyInstallation(string root)
    {
        var files = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        using (var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream("RadarIntegrity"))
        {
            if (stream == null) throw new InvalidDataException("Integrity list not found.");
            using (var reader = new StreamReader(stream))
            {
                string item;
                while ((item = reader.ReadLine()) != null)
                {
                    if (item.Length < 67 || item.Substring(64, 2) != "  ")
                        throw new InvalidDataException("Invalid integrity list.");
                    string path = Path.GetFullPath(Path.Combine(root, item.Substring(66)));
                    if (!path.StartsWith(root, StringComparison.OrdinalIgnoreCase))
                        throw new InvalidDataException("Invalid installation path.");
                    files.Add(path, item.Substring(0, 64));
                }
            }
        }
        var expected = new HashSet<string>(files.Keys, StringComparer.OrdinalIgnoreCase);
        foreach (string required in new [] { @"runtime\pythonw.exe", @"runtime\python312.dll",
            @"desktop\server.py", @"app\__init__.py", "WebView2Loader.dll",
            "Microsoft.Web.WebView2.Core.dll", "Microsoft.Web.WebView2.WinForms.dll" })
            if (!expected.Contains(Path.Combine(root, required)))
                throw new InvalidDataException("Missing required manifest entry.");
        foreach (string folder in new [] { "runtime", "desktop", "app" })
        {
            string path = Path.Combine(root, folder);
            if ((File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0)
                throw new InvalidDataException("Unexpected directory link.");
            VerifyDirectory(path, expected);
        }
        foreach (string path in Directory.EnumerateFiles(root))
        {
            string ext = Path.GetExtension(path).ToLowerInvariant();
            if ((ext == ".dll" || ext == ".pyd" || ext == ".py" || ext == ".pyc" || ext == ".pth"
                 || ext == ".pyw" || ext == ".config" || ext == ".local") && !expected.Contains(path))
                throw new InvalidDataException("Unexpected library or configuration.");
        }
        using (var hash = SHA256.Create())
        {
            foreach (var entry in files)
            {
                if ((File.GetAttributes(entry.Key) & FileAttributes.ReparsePoint) != 0)
                    throw new InvalidDataException("Unexpected link.");
                using (var input = File.OpenRead(entry.Key))
                {
                    string actual = BitConverter.ToString(hash.ComputeHash(input)).Replace("-", "");
                    if (!String.Equals(actual, entry.Value, StringComparison.OrdinalIgnoreCase))
                        throw new InvalidDataException("Component checksum mismatch.");
                }
            }
        }
    }

    [STAThread]
    private static int Main(string[] args)
    {
        bool checkOnly = args.Length == 1 && args[0] == "--verify-files";
        try
        {
            if (!SetDefaultDllDirectories(ApplicationDirectory | System32))
                throw new InvalidOperationException("DLL search policy could not be applied.");
            string root = Path.GetFullPath(AppDomain.CurrentDomain.BaseDirectory)
                .TrimEnd(Path.DirectorySeparatorChar) + Path.DirectorySeparatorChar;
            Directory.SetCurrentDirectory(root);
            VerifyInstallation(root);
        }
        catch (Exception)
        {
            if (!checkOnly)
                MessageBox.Show("No se pudo verificar la integridad de MEME RADAR. Se canceló el inicio. " +
                    "Comprueba los archivos con soporte antes de volver a instalar.",
                    "MEME RADAR", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 2;
        }
        if (!checkOnly) RadarWindow.Run(args);
        return 0;
    }
}
