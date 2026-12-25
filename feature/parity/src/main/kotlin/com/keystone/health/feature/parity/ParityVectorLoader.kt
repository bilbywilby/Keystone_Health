package com.keystone.health.feature.parity

data class ParityVectorCase(
    val name: String,
    val rawFields: Map<String, String>,
    val expected: Map<String, String>
)

data class NormalizedInputs(
    val deemedExhaustedToken: String?,
    val expeditedRequestedToken: String?,
    val internalWaivedToken: String?
)

data class NormalizedOutcome(
    val status: String,
    val exhaustion: String,
    val waived: String,
    val expedited: String,
    val reasonCode: String
) {
    fun toAssertionMap(): Map<String, String> = mapOf(
        "status" to status,
        "exhaustion" to exhaustion,
        "waived" to waived,
        "expedited" to expedited,
        "reasonCode" to reasonCode
    )
}

object ParityVectorLoader {
    fun parseLines(lines: Sequence<String>): List<ParityVectorCase> {
        val cases = mutableListOf<ParityVectorCase>()
        var currentName: String? = null
        val fields = linkedMapOf<String, String>()
        val expected = linkedMapOf<String, String>()

        fun flush() {
            val name = currentName
            if (name != null || fields.isNotEmpty() || expected.isNotEmpty()) {
                cases += ParityVectorCase(
                    name = name ?: "case_${cases.size + 1}",
                    rawFields = fields.toMap(),
                    expected = expected.toMap()
                )
            }
            currentName = null
            fields.clear()
            expected.clear()
        }

        for (rawLine in lines) {
            val trimmedForBlank = rawLine.trim()
            if (trimmedForBlank.isEmpty()) {
                flush()
                continue
            }
            if (trimmedForBlank.startsWith("#")) {
                continue
            }
            val (key, rawValue) = splitKeyValue(rawLine)
            val value = unescapeValue(rawValue)
            when {
                key == "case" -> {
                    if (currentName != null || fields.isNotEmpty() || expected.isNotEmpty()) {
                        flush()
                    }
                    currentName = value
                }
                key.startsWith("expect.") -> {
                    expected[key.removePrefix("expect.")] = value
                }
                else -> {
                    fields[key] = value
                }
            }
        }
        flush()
        return cases
    }

    fun normalizeInputs(rawFields: Map<String, String>): NormalizedInputs {
        fun resolveWithPrecedence(nestedKey: String, vararg flatKeys: String): String? {
            val chosen = if (rawFields.containsKey(nestedKey)) {
                rawFields[nestedKey]
            } else {
                flatKeys.firstNotNullOfOrNull { k -> if (rawFields.containsKey(k)) rawFields[k] else null }
            } ?: return null

            val normalized = chosen.trim().uppercase()
            if (normalized.isEmpty() || normalized == "0" || normalized == "1") {
                return null
            }
            return normalized
        }

        return NormalizedInputs(
            deemedExhaustedToken = resolveWithPrecedence("appeal.deemedExhausted", "deemedExhausted"),
            expeditedRequestedToken = resolveWithPrecedence(
                "appeal.expeditedRequested",
                "expeditedRequested",
                "expeditedExternalReviewEligible"
            ),
            internalWaivedToken = resolveWithPrecedence("appeal.internal.waived", "internalAppealWaived")
        )
    }

    fun normalizeRouterOutput(
        rawStatus: String,
        rawExhaustion: String,
        rawWaived: String,
        rawExpedited: String,
        rawReasonCode: String
    ): NormalizedOutcome = NormalizedOutcome(
        status = rawStatus.trim(),
        exhaustion = rawExhaustion.trim(),
        waived = rawWaived.trim(),
        expedited = rawExpedited.trim(),
        reasonCode = rawReasonCode.trim()
    )

    private fun splitKeyValue(line: String): Pair<String, String> {
        var i = 0
        val keyBuilder = StringBuilder()
        while (i < line.length) {
            val ch = line[i]
            if (ch == '\\' && i + 1 < line.length && line[i + 1] == '=') {
                keyBuilder.append('=')
                i += 2
            } else if (ch == '=') {
                val valuePart = line.substring(i + 1)
                return keyBuilder.toString().trim() to valuePart
            } else {
                keyBuilder.append(ch)
                i += 1
            }
        }
        error("Malformed vector line without '=': $line")
    }

    private fun unescapeValue(raw: String): String {
        val out = StringBuilder(raw.length)
        var i = 0
        while (i < raw.length) {
            val ch = raw[i]
            if (ch == '\\' && i + 1 < raw.length) {
                when (raw[i + 1]) {
                    'n' -> out.append('\n')
                    't' -> out.append('\t')
                    'r' -> out.append('\r')
                    '\\' -> out.append('\\')
                    '=' -> out.append('=')
                    else -> {
                        out.append('\\')
                        out.append(raw[i + 1])
                    }
                }
                i += 2
            } else {
                out.append(ch)
                i += 1
            }
        }
        return out.toString()
    }
}
