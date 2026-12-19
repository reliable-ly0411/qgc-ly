#pragma once

#include "Fact.h"
#include "FirmwareTextZH.h"

#include <QtCore/QRegularExpression>
#include <algorithm>

// Compile a query once, then evaluate it against the same display data as the editor.
class ParameterSearch
{
public:
    ParameterSearch(const QStringList &words, bool enhanced)
        : _enhanced(enhanced)
    {
        _terms.reserve(words.size());
        for (const QString &word : words) {
            QRegularExpression pattern(word, QRegularExpression::CaseInsensitiveOption);
            if (!pattern.isValid()) {
                pattern.setPattern(QRegularExpression::escape(word));
            }
            // Preserve existing English searches, including saved regular expressions.
            const bool chinese = enhanced && std::any_of(word.cbegin(), word.cend(), [](QChar c) {
                return c.script() == QChar::Script_Han;
            });
            _terms.append({pattern, chinese});
        }
    }

    bool matches(Fact &fact) const
    {
        const FactMetaData *meta = fact.metaData();
        for (const Term &term : _terms) {
            const auto &re = term.pattern;
            if (fact.name().contains(re) || fact.shortDescription().contains(re) || fact.longDescription().contains(re)) {
                continue;
            }
            // Anchors on the original English field must still work after a language change.
            if (_enhanced && meta && (meta->shortDescription().contains(re) || meta->longDescription().contains(re))) {
                continue;
            }
            if (term.chinese && meta && fact.hasFirmwareTranslations() &&
                (matchesLabel(re, FirmwareTextZH::group(fact.category()), fact.category()) ||
                 matchesLabel(re, FirmwareTextZH::group(fact.group()), fact.group()) ||
                 matchesOptions(re, fact.displayEnumStrings(), meta->enumStrings()) ||
                 matchesOptions(re, fact.bitmaskStrings(), meta->bitmaskStrings()))) {
                continue;
            }
            return false;
        }
        return true;
    }

private:
    struct Term {
        QRegularExpression pattern;
        bool chinese;
    };

    static bool matchesLabel(const QRegularExpression &re, const QString &label, const QString &original)
    {
        if (label == original) {
            return false;
        }
        // Also match a Chinese-only expression such as ^自稳$ against “Stabilize (自稳)”.
        // Options put the key first. Descriptions still put it last.
        const QString prefix = original + QStringLiteral(" (");
        if (label.startsWith(prefix) && label.endsWith(QLatin1Char(')')) &&
            label.mid(prefix.size(), label.size() - prefix.size() - 1).contains(re)) {
            return true;
        }
        const QString suffix = QStringLiteral(" (") + original + QLatin1Char(')');
        return label.contains(re) || (label.endsWith(suffix) && label.chopped(suffix.size()).contains(re));
    }

    static bool matchesOptions(const QRegularExpression &re, const QStringList &labels, const QStringList &originals)
    {
        for (qsizetype i = 0; i < labels.size() && i < originals.size(); ++i) {
            if (matchesLabel(re, labels.at(i), originals.at(i))) {
                return true;
            }
        }
        return false;
    }

    QList<Term> _terms;
    const bool _enhanced;
};
