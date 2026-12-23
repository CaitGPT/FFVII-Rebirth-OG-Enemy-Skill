// OG Enemy Skill: reading OGEnemySkill.ini. Plain "Key=Value" lines; sections, case and spaces don't matter; ";" or "#" starts a
// comment. Unknown keys and bad values keep the default and are named in the log. The same rules as OG Summoning Mechanics'.
#pragma once
#include <cctype>
#include <cstdlib>
#include <string>

namespace OGEnemySkill::Ini
{
    struct Values { int chance = 100, bonus = 8, lead = 40; bool knocked_out = true, support = true, after_battle = false; };

    // Lower case, without spaces, "_" or "-": "At once" and "AtOnce" are the same.
    inline std::string Word(const std::string& v)
    {
        std::string l;
        for (unsigned char c : v)
            if (!std::isspace(c) && c != '_' && c != '-') l += char(std::tolower(c));
        return l;
    }
    inline bool Yes(const std::string& w, bool& out)
    {
        const bool on = w == "1" || w == "true" || w == "yes" || w == "on", off = w == "0" || w == "false" || w == "no" || w == "off";
        if (on || off) out = on;
        return on || off;
    }
    inline bool Number(const std::string& w, int lo, int hi, int& out)
    {
        char* end = nullptr;
        const double d = std::strtod(w.c_str(), &end);
        if (w.empty() || *end || !(d >= lo && d <= hi)) return false;
        out = int(d);
        return true;
    }
    inline Values Parse(const std::string& text, std::string& notes)
    {
        Values s;
        for (size_t at = 0; at <= text.size();) {
            size_t end = text.find('\n', at);
            if (end == std::string::npos) end = text.size();
            std::string line = text.substr(at, end - at);
            at = end + 1;
            if (const size_t c = line.find_first_of(";#"); c != std::string::npos) line.resize(c);
            const size_t eq = line.find('=');
            const std::string key = Word(line.substr(0, eq == std::string::npos ? line.size() : eq)), v = eq == std::string::npos ? "" : Word(line.substr(eq + 1));
            if (key.empty() || key[0] == '[') continue;
            bool ok = false;
            if (key == "learnchance") ok = Number(v, 0, 100, s.chance);
            else if (key == "learnwhenknockedout") ok = Yes(v, s.knocked_out);
            else if (key == "learnsupportskills") ok = Yes(v, s.support);
            else if (key == "learntiming") { ok = v == "atonce" || v == "afterbattle"; if (ok) s.after_battle = v == "afterbattle"; }
            else if (key == "goblinbeatdownbonus") ok = Number(v, 1, 99, s.bonus);
            else if (key == "goblinbeatdownlead") ok = Number(v, 0, 100, s.lead);
            if (!ok) notes += " (ignored: " + key + "=" + v + ")";
        }
        return s;
    }
}
