// (1.79.3) The tiles of the start box that the site decides (SiteNews.cs, Luca: «qualcosa che posso gestire io dal sito
// … una miniatura della 2.0.0 coming soon … se qualcuno non ha internet non deve esserci un errore, mettiamo altro di
// predefinito»). The news.json of the site (server/inapp/news.json of this repository) read by each version; the rules
// of a file (versions, days, languages, order, safe addresses); offline, a broken file, an error page, a picture that
// is not one: never an exception, the tiles of before (or none: «Modelli gratuiti»).
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Runtime.CompilerServices;
using System.Threading.Tasks;
using Simpler;

static class Program
{
    static readonly List<string> Bad = new();
    static void Want(bool ok, string why) { if (!ok) Bad.Add(why); }

    static string Here([CallerFilePath] string p = "") => Path.GetDirectoryName(p)!;

    static async Task<int> Main(string[] args)
    {
        AppInstance.Prefix = "site_news_check_";          // (its own log, not the app.log of Simpler)
        var file = args.Length > 0 ? args[0] : Path.Combine(Here(), "..", "..", "server", "inapp", "news.json");
        // (the copy on GitHub has no server folder: the file as published, kept here)
        var json = File.Exists(file) ? File.ReadAllText(file) : Published;
        if (!File.Exists(file)) file = "(the copy in this test)";
        Console.WriteLine("SITENEWS file " + (File.Exists(file) ? Path.GetFullPath(file) : file));
        var day = new DateTime(2026, 12, 2);
        string Ids(string v, string lang = "it") => string.Join(",", SiteNews.Pick(json, v, lang, day).Select(i => i.Id));
        foreach (var v in new[] { "1.72.0", "1.79.0", "1.79.1", "1.79.2", "1.79.3", "1.85.4", "2.0.0" })
            Console.WriteLine($"SITENEWS {v}: {Ids(v)}  en: {string.Join(" | ", SiteNews.Pick(json, v, "en", day).Select(i => i.Title))}");
        Want(Ids("1.79.3") == "coming-2.0" && Ids("1.85.4") == "coming-2.0", "1.79.3 (and the DEV) must see «Simpler 2.0 coming soon»");
        Want(Ids("2.0.0") == "", "2.0.0 must not see «2.0 coming soon»");
        // (a file with an item per version: the versions it is for)
        var vers = Sample;
        string VIds(string v) => string.Join(",", SiteNews.Pick(vers, v, "it", day).Select(i => i.Id));
        Want(VIds("1.79.0") == "upgrade-1.79.2" && VIds("1.79.1") == "upgrade-1.79.2" && VIds("1.79.2") == "news-1.79.3"
             && VIds("1.79.3") == "coming-2.0" && VIds("1.72.0") == "", "minVersion / maxVersion: each version its tile");
        var t = SiteNews.Pick(json, "1.79.3", "en", day).FirstOrDefault();
        Want(t != null && t.Inside && t.Page.StartsWith("https://www.rodluc.com/simpler/inapp/") && t.Picture.StartsWith("https://www.rodluc.com/simpler/inapp/"), "the tile of 1.79.3: page and picture of rodluc.com/simpler/inapp/");
        Want(t != null && t.Page.Contains("-en."), "in English the English page");
        // rules
        var rules = @"{""schema"":1,""future"":true,""items"":[
          {""id"":""a"",""title"":""A"",""thumb"":""a.jpg"",""url"":""a.html"",""order"":3},
          {""id"":""b"",""title"":{""it"":""B""},""thumb"":""b.jpg"",""url"":""b.html"",""order"":1,""newField"":5},
          {""id"":""c"",""title"":""C"",""thumb"":""c.jpg"",""url"":""c.html"",""order"":2},
          {""id"":""d"",""title"":""D"",""thumb"":""d.jpg"",""url"":""d.html"",""order"":0},
          {""id"":""late"",""title"":""L"",""thumb"":""l.jpg"",""url"":""l.html"",""from"":""2027-01-01""},
          {""id"":""old"",""title"":""O"",""thumb"":""o.jpg"",""url"":""o.html"",""until"":""2026-11-01""},
          {""id"":""evil"",""title"":""E"",""thumb"":""https://evil.com/x.jpg"",""url"":""x.html""},
          {""id"":""evil2"",""title"":""E"",""thumb"":""x.jpg"",""url"":""https://evil.com/""},
          {""id"":""http"",""title"":""H"",""thumb"":""x.jpg"",""url"":""http://www.rodluc.com/simpler/inapp/x.html""},
          {""id"":""gh"",""title"":""G"",""thumb"":""x.jpg"",""url"":""https://github.com/lucarodolfi1970/Simpler"",""order"":9},
          {""id"":""notitle"",""thumb"":""x.jpg"",""url"":""x.html""},
          {""id"":""badver"",""title"":""V"",""thumb"":""x.jpg"",""url"":""x.html"",""minVersion"":""abc""},
          ""a string"", 5, null
        ]}";
        var r = SiteNews.Pick(rules, "1.79.3", "en", day);
        Console.WriteLine("SITENEWS rules: " + string.Join(",", r.Select(i => i.Id + (i.Inside ? "" : "(browser)"))));
        Want(string.Join(",", r.Select(i => i.Id)) == "d,b,c", "at most 3, by order; the Italian title when there is no English one; only rodluc.com pictures, only https pages of rodluc.com/github.com, dates, a title");
        var all = SiteNews.Pick(rules.Replace(@"""order"":0", @"""order"":20").Replace(@"""order"":3", @"""order"":21").Replace(@"""order"":2", @"""order"":22"), "1.79.3", "it", day);
        Want(all.Any(i => i.Id == "gh" && !i.Inside), "a github.com page opens in the browser");
        foreach (var broken in new[] { "", "nope", "<html>error</html>", "{\"schema\":2,\"items\":[]}", "{\"items\":{}}", "[1,2]", null })
            Want(SiteNews.Pick(broken, "1.79.3", "it", day).Count == 0, "a broken file gives tiles: " + broken);
        Want(SiteNews.Pick(json, "dev", "it", day).Count == 0, "a version that is not one gives tiles");
        // the PC: kept file, offline, an error page, a picture that is not one
        SiteNews.Folder = Path.Combine(Path.GetTempPath(), "simpler_news_check_" + Guid.NewGuid().ToString("N"));
        try
        {
            var jpg = new byte[] { 0xFF, 0xD8, 0xFF, 0xE0, 1, 2, 3, 4, 5, 6 };
            Want(!(await SiteNews.Refresh("1.79.3", day, _ => Task.FromResult<byte[]?>(null))), "offline: changed");
            Want(SiteNews.Cached("1.79.3", "it", day).Count == 0, "offline, never read: tiles (must be none: «Modelli gratuiti»)");
            var site = new Dictionary<string, byte[]?> { [SiteNews.Url] = Encoding.UTF8.GetBytes(json) };
            Task<byte[]?> Get(string u) => Task.FromResult(site.TryGetValue(u, out var b) ? b : jpg);
            Want(await SiteNews.Refresh("1.79.3", day, Get), "the first read: not changed");
            var c = SiteNews.Cached("1.79.3", "it", day);
            Want(c.Count == 1 && c[0].Id == "coming-2.0" && File.Exists(SiteNews.PictureFile(c[0].Picture)), "after the read: the tile and its picture kept");
            Want(!(await SiteNews.Refresh("1.79.3", day, Get)), "the same file again: changed");
            Want(!(await SiteNews.Refresh("1.79.3", day, _ => Task.FromResult<byte[]?>(null))) && SiteNews.Cached("1.79.3", "it", day).Count == 1, "offline after a read: the tile of before must stay");
            site[SiteNews.Url] = Encoding.UTF8.GetBytes("<html>500</html>");
            Want(!(await SiteNews.Refresh("1.79.3", day, Get)) && SiteNews.Cached("1.79.3", "it", day).Count == 1, "an error page: the tile of before must stay");
            site[SiteNews.Url] = Encoding.UTF8.GetBytes(json.Replace("coming-2.0", "coming-2.0b").Replace("v2.jpg", "v2b.jpg"));
            Task<byte[]?> GetBadPic(string u) => Task.FromResult(site.TryGetValue(u, out var b) ? b : Encoding.UTF8.GetBytes("<html>not found</html>"));
            await SiteNews.Refresh("1.79.3", day, GetBadPic);
            Want(SiteNews.Cached("1.79.3", "it", day).Count == 0, "a picture that is not one: the tile shown without it");
            Want(!File.Exists(SiteNews.PictureFile("https://www.rodluc.com/simpler/inapp/news/v2b.jpg")), "a picture that is not one was kept");
            site[SiteNews.Url] = Encoding.UTF8.GetBytes("﻿" + json);
            await SiteNews.Refresh("1.79.3", day, Get);
            Want(SiteNews.Cached("1.79.3", "it", day).Count == 1, "a file with BOM (Notepad) not read");
            await SiteNews.Refresh("1.79.3", day, _ => throw new InvalidOperationException("boom"));     // (never throws)
        }
        catch (Exception ex) { Bad.Add("exception " + ex.GetType().Name + " " + ex.Message); }
        finally { try { Directory.Delete(SiteNews.Folder, true); } catch { } }
        Console.WriteLine(Bad.Count == 0 ? "SITENEWS_OK the tiles of the site: by version, language and day, at most 3, safe addresses only; offline or a broken file never an error"
                                         : "SITENEWS_FAIL " + string.Join("; ", Bad));
        return Bad.Count == 0 ? 0 : 1;
    }

    const string Published = @"{
  ""schema"": 1,
  ""items"": [
    {
      ""id"": ""coming-2.0"",
      ""title"": {
        ""it"": ""Simpler 2.0 in arrivo"",
        ""en"": ""Simpler 2.0 coming soon""
      },
      ""thumb"": ""news/v2.jpg"",
      ""url"": {
        ""it"": ""news/2.0-it.html"",
        ""en"": ""news/2.0-en.html""
      },
      ""minVersion"": ""1.79.3"",
      ""maxVersion"": ""1.99.99""
    }
  ]
}
";

    const string Sample = @"{""schema"":1,""items"":[
      {""id"":""upgrade-1.79.2"",""title"":{""it"":""Passa alla 1.79.2"",""en"":""Upgrade to 1.79.2""},""thumb"":""news/v1792.jpg"",""url"":{""it"":""news/1.79.2-it.html"",""en"":""news/1.79.2-en.html""},""minVersion"":""1.79.0"",""maxVersion"":""1.79.1""},
      {""id"":""news-1.79.3"",""title"":{""it"":""Novità della 1.79.3"",""en"":""What's new in 1.79.3""},""thumb"":""news/v1793.jpg"",""url"":{""it"":""news/1.79.3-it.html"",""en"":""news/1.79.3-en.html""},""minVersion"":""1.79.2"",""maxVersion"":""1.79.2""},
      {""id"":""coming-2.0"",""title"":{""it"":""Simpler 2.0 in arrivo"",""en"":""Simpler 2.0 coming soon""},""thumb"":""news/v2.jpg"",""url"":{""it"":""news/2.0-it.html"",""en"":""news/2.0-en.html""},""minVersion"":""1.79.3"",""maxVersion"":""1.99.99""}
    ]}";
}
