package com.keystone.health.ui.audit

// androidTest support: in-memory SharedPreferences fake for on-device tests.
// persistence/reset/undo state machine, so KeystoneThemeStore logic is
// testable with plain JUnit 4 (./gradlew test), no emulator or Robolectric.

import android.content.SharedPreferences

class InMemorySharedPreferences : SharedPreferences {
    private val store = LinkedHashMap<String, Any?>()
    private val listeners = LinkedHashSet<SharedPreferences.OnSharedPreferenceChangeListener>()

    override fun getAll(): MutableMap<String, *> = store.toMutableMap()

    override fun getString(key: String?, defValue: String?): String? {
        if (key == null || !store.containsKey(key)) return defValue
        return store[key] as? String ?: defValue
    }

    override fun getStringSet(key: String?, defValues: MutableSet<String>?): MutableSet<String>? {
        if (key == null || !store.containsKey(key)) return defValues
        @Suppress("UNCHECKED_CAST")
        val raw = store[key] as? Set<String> ?: return defValues
        return raw.toMutableSet()
    }

    override fun getInt(key: String?, defValue: Int): Int =
        (store[key] as? Int) ?: defValue

    override fun getLong(key: String?, defValue: Long): Long =
        (store[key] as? Long) ?: defValue

    override fun getFloat(key: String?, defValue: Float): Float =
        (store[key] as? Float) ?: defValue

    override fun getBoolean(key: String?, defValue: Boolean): Boolean =
        (store[key] as? Boolean) ?: defValue

    override fun contains(key: String?): Boolean = key != null && store.containsKey(key)

    override fun edit(): SharedPreferences.Editor = EditorImpl()

    override fun registerOnSharedPreferenceChangeListener(
        listener: SharedPreferences.OnSharedPreferenceChangeListener?
    ) {
        if (listener != null) listeners += listener
    }

    override fun unregisterOnSharedPreferenceChangeListener(
        listener: SharedPreferences.OnSharedPreferenceChangeListener?
    ) {
        if (listener != null) listeners -= listener
    }

    private inner class EditorImpl : SharedPreferences.Editor {
        private val pendingPut = LinkedHashMap<String, Any?>()
        private val pendingRemove = LinkedHashSet<String>()
        private var clearRequested = false

        override fun putString(key: String?, value: String?): SharedPreferences.Editor {
            if (key != null) {
                pendingRemove.remove(key)
                pendingPut[key] = value
            }
            return this
        }

        override fun putStringSet(
            key: String?,
            values: MutableSet<String>?
        ): SharedPreferences.Editor {
            if (key != null) {
                pendingRemove.remove(key)
                pendingPut[key] = values?.toSet()
            }
            return this
        }

        override fun putInt(key: String?, value: Int): SharedPreferences.Editor {
            if (key != null) {
                pendingRemove.remove(key)
                pendingPut[key] = value
            }
            return this
        }

        override fun putLong(key: String?, value: Long): SharedPreferences.Editor {
            if (key != null) {
                pendingRemove.remove(key)
                pendingPut[key] = value
            }
            return this
        }

        override fun putFloat(key: String?, value: Float): SharedPreferences.Editor {
            if (key != null) {
                pendingRemove.remove(key)
                pendingPut[key] = value
            }
            return this
        }

        override fun putBoolean(key: String?, value: Boolean): SharedPreferences.Editor {
            if (key != null) {
                pendingRemove.remove(key)
                pendingPut[key] = value
            }
            return this
        }

        override fun remove(key: String?): SharedPreferences.Editor {
            if (key != null) {
                pendingPut.remove(key)
                pendingRemove += key
            }
            return this
        }

        override fun clear(): SharedPreferences.Editor {
            clearRequested = true
            pendingPut.clear()
            pendingRemove.clear()
            return this
        }

        override fun commit(): Boolean {
            apply()
            return true
        }

        override fun apply() {
            val changedKeys = LinkedHashSet<String>()
            if (clearRequested) {
                changedKeys += store.keys
                store.clear()
                clearRequested = false
            }
            for (key in pendingRemove) {
                if (store.remove(key) != null || store.containsKey(key)) {
                    changedKeys += key
                }
            }
            for ((key, value) in pendingPut) {
                store[key] = value
                changedKeys += key
            }
            pendingPut.clear()
            pendingRemove.clear()

            for (key in changedKeys) {
                for (listener in listeners) {
                    listener.onSharedPreferenceChanged(this@InMemorySharedPreferences, key)
                }
            }
        }
    }
}
