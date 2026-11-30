using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Net.Http;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Nodes;
using System.Threading.Tasks;

namespace Simpler
{
    /// <summary>
    /// (1.79.3, Luca: «vorrei creare più gestione tra l'app e l'utente … qualcosa che posso gestire io dal sito … se
    /// qualcuno non ha internet non deve esserci un errore, mettiamo altro di predefinito») The tiles of the start box
    /// that the site decides: www.rodluc.com/simpler/inapp/news.json lists them (title it/en, picture, page, for which
    /// versions and from/until which day); the app shows at most MaxTiles of those meant for its version and language,
    /// in place of «Modelli gratuiti» - which stays when there is nothing (never read, offline, a broken file).
    /// The file and the pictures are kept on the PC (the last good ones: offline the tiles stay as they were); read
    /// again a little after every start, with «Controlla automaticamente gli aggiornamenti» on. Nothing of the user is
    /// sent. Only text, a picture of rodluc.com and a page of rodluc.com (or github.com, in the browser): a tile can only
    /// open a page. No WPF here (tools/site_news_check: the choice of the tiles, offline, a broken file).
    /// </summary>
    public static class SiteNews
    {
        public const string Url = "https://www.rodluc.com/simpler/inapp/news.json";
        public const int MaxTiles = 3;
        const int MaxJson = 256 * 1024, MaxPicture = 1024 * 1024, MaxTitle = 40;
        static readonly HttpClient Http = new HttpClient { Timeout = TimeSpan.FromSeconds(6) };

        public sealed class Item
        {
            public string Id = "", Title = "", Picture = "", Page = "";
            public int Order;
            public bool Inside;          // the page opens in the space of the view (rodluc.com/simpler/inapp/); else in the browser
        }

        public static string Folder = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Simpler", "news");
        static string CacheFile => Path.Combine(Folder, "news.json");

        /// <summary>"1.79.3" -> [1, 79, 3]; null when it is not a version.</summary>
        public static int[]? Ver(string? s)
        {
            if (string.IsNullOrWhiteSpace(s)) return null;
            var p = s.Trim().Split('.');
            if (p.Length < 1 || p.Length > 4) return null;
            var o = new int[4];
            for (int i = 0; i < p.Length; i++) if (!int.TryParse(p[i], out o[i]) || o[i] < 0) return null;
            return o;
        }

        static int Cmp(int[] a, int[] b)
        {
            for (int i = 0; i < 4; i++) if (a[i] != b[i]) return a[i].CompareTo(b[i]);
            return 0;
        }

        /// <summary>Only https on rodluc.com (default port), inside /simpler/.</summary>
        public static bool SiteUrl(Uri? u)
            => u != null && u.Scheme == Uri.UriSchemeHttps && u.IsDefaultPort && u.Host.ToLowerInvariant() is "www.rodluc.com" or "rodluc.com"
               && u.AbsolutePath.StartsWith("/simpler/", StringComparison.OrdinalIgnoreCase);

        static readonly Uri Base = new Uri("https://www.rodluc.com/simpler/inapp/");

        static string Text(JsonNode? n, string lang)
        {
            try
            {
                if (n is JsonValue v) return v.GetValue<string>() ?? "";
                if (n is JsonObject o)
                {
                    var other = lang == "en" ? "it" : "en";
                    foreach (var k in new[] { lang, other })
                        if (o[k] is JsonValue x && x.GetValue<string>() is string s && s.Trim() != "") return s;
                }
            }
            catch { }
            return "";
        }

        static DateTime? Day(JsonNode? n)
        {
            try
            {
                if (n is JsonValue v && DateTime.TryParseExact(v.GetValue<string>(), "yyyy-MM-dd", System.Globalization.CultureInfo.InvariantCulture,
                                                                 System.Globalization.DateTimeStyles.None, out var d)) return d;
            }
            catch { }
            return null;
        }

        /// <summary>The file is one Simpler understands (schema 1, a list «items»).</summary>
        public static bool Valid(string? json)
        {
            try { return json != null && JsonNode.Parse(json) is JsonObject o && (int?)o["schema"] == 1 && o["items"] is JsonArray; }
            catch { return false; }
        }

        /// <summary>The tiles for this version and language on this day (in order, at most MaxTiles); empty for a file
        /// that is not valid. An item with a missing or wrong title, picture or page is left out; fields not known are
        /// ignored (a newer file still works here).</summary>
        public static List<Item> Pick(string? json, string version, string lang, DateTime today)
        {
            var outp = new List<Item>();
            if (!Valid(json)) return outp;
            var me = Ver(version);
            if (me == null) return outp;
            var arr = (JsonArray)((JsonObject)JsonNode.Parse(json!)!)["items"]!;
            int n = 0;
            foreach (var node in arr)
            {
                n++;
                if (node is not JsonObject o) continue;
                try
                {
                    if (o["minVersion"] != null) { var a = Ver(Text(o["minVersion"], lang)); if (a == null || Cmp(me, a) < 0) continue; }
                    if (o["maxVersion"] != null) { var b = Ver(Text(o["maxVersion"], lang)); if (b == null || Cmp(me, b) > 0) continue; }
                    if (o["from"] != null) { var f = Day(o["from"]); if (f == null || today.Date < f.Value) continue; }
                    if (o["until"] != null) { var u = Day(o["until"]); if (u == null || today.Date > u.Value) continue; }
                    var title = Text(o["title"], lang).Trim();
                    if (title == "") continue;
                    if (title.Length > MaxTitle) title = title.Substring(0, MaxTitle - 1).TrimEnd() + "…";
                    if (!Uri.TryCreate(Base, Text(o["thumb"], lang), out var pic) || !SiteUrl(pic)) continue;
                    if (!Uri.TryCreate(Base, Text(o["url"], lang), out var page)) continue;
                    bool inside = SiteUrl(page) && page.AbsolutePath.StartsWith("/simpler/inapp/", StringComparison.OrdinalIgnoreCase);
                    if (!inside && !UpdateCheckSafe(page)) continue;
                    int order = 1000 + n;
                    try { if (o["order"] is JsonValue ov) order = ov.GetValue<int>(); } catch { }
                    var id = Text(o["id"], lang);
                    outp.Add(new Item { Id = id == "" ? "item" + n : id, Title = title, Picture = pic.AbsoluteUri, Page = page.AbsoluteUri, Order = order, Inside = inside });
                }
                catch { }
            }
            return outp.OrderBy(i => i.Order).Take(MaxTiles).ToList();
        }

        /// <summary>As UpdateCheck.SafeUrl: https on rodluc.com or github.com.</summary>
        static bool UpdateCheckSafe(Uri u)
            => u.Scheme == Uri.UriSchemeHttps && u.IsDefaultPort && u.Host.ToLowerInvariant() is "www.rodluc.com" or "rodluc.com" or "github.com";

        /// <summary>Where the picture of a tile is kept on the PC.</summary>
        public static string PictureFile(string url)
        {
            var h = Convert.ToHexString(SHA1.HashData(Encoding.UTF8.GetBytes(url))).Substring(0, 16).ToLowerInvariant();
            return Path.Combine(Folder, h + (url.EndsWith(".png", StringComparison.OrdinalIgnoreCase) ? ".png" : ".jpg"));
        }

        /// <summary>The tiles from the file kept on the PC (nothing kept: none) - with their pictures already there.</summary>
        public static List<Item> Cached(string version, string lang, DateTime today)
        {
            string? json = null;
            try { if (File.Exists(CacheFile)) json = File.ReadAllText(CacheFile); } catch { }
            return Pick(json, version, lang, today).Where(i => File.Exists(PictureFile(i.Picture))).ToList();
        }

        static bool Picture(byte[] b)
            => b.Length > 8 && ((b[0] == 0xFF && b[1] == 0xD8) || (b[0] == 0x89 && b[1] == 0x50 && b[2] == 0x4E && b[3] == 0x47));

        /// <summary>The file read again from the site, kept when it is valid, with the pictures of the tiles of this
        /// version (both languages). True when the tiles shown here changed. Never throws: offline, an error page,
        /// a broken file - the one kept stays.</summary>
        public static async Task<bool> Refresh(string version, DateTime today, Func<string, Task<byte[]?>>? get = null)
        {
            get ??= Download;
            try
            {
                string Sig(List<Item> l) => string.Join("|", l.Select(i => i.Id + i.Title + i.Picture + i.Page));
                var before = Sig(Cached(version, "it", today)) + "#" + Sig(Cached(version, "en", today));
                var data = await get(Url).ConfigureAwait(false);
                if (data == null || data.Length > MaxJson) { AppLog.Write("site news: no answer"); return false; }
                var json = Encoding.UTF8.GetString(data).TrimStart('﻿');
                if (!Valid(json)) { AppLog.Write("site news: the file of the site is not valid, kept the one before"); return false; }
                Directory.CreateDirectory(Folder);
                foreach (var it in Pick(json, version, "it", today).Concat(Pick(json, version, "en", today)))
                {
                    var f = PictureFile(it.Picture);
                    if (File.Exists(f)) continue;
                    var b = await get(it.Picture).ConfigureAwait(false);
                    if (b == null || b.Length > MaxPicture || !Picture(b)) { AppLog.Write("site news: picture not valid " + it.Picture); continue; }
                    File.WriteAllBytes(f + ".tmp", b);
                    File.Move(f + ".tmp", f, true);
                }
                File.WriteAllText(CacheFile + ".tmp", json);
                File.Move(CacheFile + ".tmp", CacheFile, true);
                var after = Sig(Cached(version, "it", today)) + "#" + Sig(Cached(version, "en", today));
                AppLog.Write($"site news: {Pick(json, version, "it", today).Count} tiles for {version}" + (after != before ? " (changed)" : ""));
                return after != before;
            }
            catch (Exception ex) { AppLog.Write("site news: " + ex.GetType().Name); return false; }
        }

        static async Task<byte[]?> Download(string url)
        {
            try
            {
                using var resp = await Http.GetAsync(url).ConfigureAwait(false);
                if (!resp.IsSuccessStatusCode) return null;
                return await resp.Content.ReadAsByteArrayAsync().ConfigureAwait(false);
            }
            catch { return null; }
        }
    }
}
