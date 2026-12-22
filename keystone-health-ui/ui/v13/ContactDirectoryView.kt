package com.keystone.health.ui.v13

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Chip
import androidx.compose.material3.ChipGroup
import androidx.compose.material3.Card
import androidx.compose.material3.OutlinedCard
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.adaptive.ExperimentalMaterial3AdaptiveApi
import androidx.compose.material3.iconButton
import androidx.compose.material3.icons.Icons
import androidx.compose.material3.icons.filled.Menu
import androidx.compose.material3.icons.outlined.Person
import androidx.compose.material3.icons.outlined.Search
import androidx.compose.material3.icons.outlined.Delete
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.input.key.Key
import androidx.compose.ui.input.key.keyEvent
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import java.time.Instant

@Composable
fun ContactDirectoryView(
    contactEntries: List<ContactEntry> = emptyList(),
    helpResources: List<HelpResource> = emptyList(),
    onSearch: (String) -> Unit = { },
    onDeleteContact: (ContactEntry) -> Unit = { },
    modifier: Modifier = Modifier.fillMaxSize(),
) {
    val searchText by remember { mutableStateOf("") }
    val filteredContacts = if (searchText.isNotBlank()) {
        contactEntries.filter { it.nameEn.contains(searchText, ignoreCase = true) || it.nameEs.contains(searchText, ignoreCase = true) }
    } else {
        contactEntries
    }

    Surface(
        modifier = modifier.fillMaxSize(),
        color = MaterialTheme.colorScheme.surface,
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
            horizontalAlignment = Alignment.Start,
        ) {
            // Search section
            OutlinedCard(
                modifier = Modifier.fillMaxWidth().padding(bottom = 8.dp),
                color = MaterialTheme.colorScheme.surface,
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    TextField(
                        value = searchText,
                        onValueChange = { searchText = it },
                        placeholder = if (useSpanish) "Buscar contacto" else "Search contact",
                        modifier = Modifier.weight(1f),
                    )
                    iconButton(
                        onClick = { onSearch(searchText); searchText = "" },
                        modifier = Modifier.size(36.dp),
                    ) {
                        Icon(
                            imageVector = Icons.Outlined.Search,
                            contentDescription = if (useSpanish) "Buscar" else "Search",
                            tint = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }
            }

            // Contact entries list
            if (filteredContacts.isEmpty()) {
                Text(
                    text = if (useSpanish) "No hay contactos guardados" else "No contacts saved",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    textAlign = androidx.compose.ui.Alignment.Center,
                )
            } else {
                ChipGroup(
                    modifier = Modifier.fillMaxWidth(),
                    flowArrangement = Arrangement.SpaceBetween,
                    elevation = 1.dp,
                    shadowColor = MaterialTheme.colorScheme.shadow,
                    chips = filteredContacts.map { contact ->
                        ContactChip(
                            contact = contact,
                            onDelete = { onDeleteContact(contact) },
                        )
                    }
                )
            }

            // Help resources section
            if (helpResources.isNotEmpty()) {
                Text(
                    text = if (useSpanish) "Recursos de ayuda" else "Help Resources",
                    style = MaterialTheme.typography.titleMedium,
                    modifier = Modifier.padding(top = 16.dp),
                )
                ChipGroup(
                    modifier = Modifier.fillMaxWidth(),
                    flowArrangement = Arrangement.SpaceBetween,
                    elevation = 1.dp,
                    shadowColor = MaterialTheme.colorScheme.shadow,
                    chips = helpResources.map { resource ->
                        ResourceChip(
                            resource = resource,
                        )
                    }
                )
            }
        }
    }
}

@Composable
private fun ContactChip(
    contact: ContactEntry,
    onDelete: () -> Unit,
    useSpanish: Boolean = false,
) {
    Surface(
        modifier = Modifier.fillMaxWidth(),
        color = MaterialTheme.colorScheme.surface,
        shadowElevation = 1.dp,
    ) {
        Column(
            modifier = Modifier.padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
            horizontalAlignment = Alignment.Start,
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                // Contact info
                Column(
                    verticalArrangement = Arrangement.Center,
                    crossAlignment = Alignment.Center,
                ) {
                    Text(
                        text = contact.nameEn,
                        style = MaterialTheme.typography.titleMedium,
                        overflow = TextOverflow.Ellipsis,
                        maxLines = 1,
                    )
                    Text(
                        text = contact.nameEs,
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        overflow = TextOverflow.Ellipsis,
                        maxLines = 1,
                    )
                    Text(
                        text = contact.organization,
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        overflow = TextOverflow.Ellipsis,
                        maxLines = 1,
                    )
                }

                // Action buttons
                if (!contact.isCompleted) {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        Arrangement.End,
                    ) {
                        iconButton(
                            onClick = onDelete,
                            modifier = Modifier.size(28.dp),
                        ) {
                            Icon(
                                imageVector = Icons.Outlined.Delete,
                                contentDescription = if (useSpanish) "Eliminar contacto" else "Delete contact",
                                tint = MaterialTheme.colorScheme.onError,
                            )
                        }
                    }
                }
            }

            // Contact details
            if (contact.phone.isNotBlank() || contact.email.isNotBlank()) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    if (contact.phone.isNotBlank()) {
                        Text(
                            text = contact.phone,
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            overflow = TextOverflow.Ellipsis,
                            maxLines = 1,
                        )
                    }
                    if (contact.email.isNotBlank()) {
                        Text(
                            text = contact.email,
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            overflow = TextOverflow.Ellipsis,
                            maxLines = 1,
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun ResourceChip(
    resource: HelpResource,
    useSpanish: Boolean = false,
) {
    Surface(
        modifier = Modifier.fillMaxWidth(),
        color = MaterialTheme.colorScheme.surface,
        shadowElevation = 1.dp,
    ) {
        Chip(
            modifier = Modifier.fillMaxWidth(),
            label = {
                Text(
                    text = resource.titleEn,
                    style = MaterialTheme.typography.bodyMedium,
                    overflow = TextOverflow.Ellipsis,
                    maxLines = 1,
                )
            },
            onClick = { },
            filterLabel = {
                Text(resourceTypeLabel(resource.resourceType))
            }
        )
    }
}

fun resourceTypeLabel(type: ResourceType): String {
    return when (type) {
        ResourceType.LEGAL_AID -> if (useSpanish) "Asistencia legal" else "Legal aid"
        ResourceType.PA_Agency -> if (useSpanish) "Agencia de Pennsylvania" else "Pennsylvania agency"
        ResourceType.INSURANCE_COMPANY -> if (useSpanish) "Compañía de seguros" else "Insurance company"
        ResourceType.NONPROFIT -> if (useSpanish) "Organización sin fines de lucro" else "Non-profit organization"
        ResourceType.ONLINE_PORTAL -> if (useSpanish) "Portal en línea" else "Online portal"
        ResourceType.OTHER -> if (useSpanish) "Otro" else "Other"
    }
}