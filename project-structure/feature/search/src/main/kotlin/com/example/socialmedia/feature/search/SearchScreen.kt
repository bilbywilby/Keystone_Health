package com.example.socialmedia.feature.search

import androidx.compose.foundation.text.border
import androidx.compose.foundation.text.input.ImeAction
import androidx.compose.foundation.text.input.KeyboardActions
import androidx.compose.foundation.text.input.KeyboardOptions
import androidx.compose.material3.TextField
import androidx.compose.material3.Icon
import androidx.compose.material3.TextButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.Unit
import androidx.compose.ui.input.key.KeyEvent
import androidx.compose.ui.input.key.KeyEventType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.focus.requestFocus
import androidx.compose.ui.focus.isFocused
import com.example.socialmedia.R
import com.example.socialmedia.core.common.Extensions
import com.example.socialmedia.core.domain.entities.Post
import com.example.socialmedia.feature.home.HomeScreen

@Composable
fun SearchScreen(
    onSearch: (query: String) -> Unit,
    onBack: () -> Unit
) {
    var query by remember { mutableStateOf("") }

    Column(
        modifier = Modifier.fillMaxSize().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        // Search text field
        TextField(
            value = query,
            onValueChange = { query = it },
            label = { Text("Search posts...") },
            placeholder = { Text("Enter search term") },
            keyboardOptions = KeyboardOptions(
                action ImeAction.Done,
                keyboardType = KeyboardType.Text
            ),
            imeActions = ImeAction.Done,
            modifier = Modifier
                .fillMaxWidth(),
            border = border(
                shape = MaterialTheme.shapes.small,
                color = MaterialTheme.colors.textInputDefault
            )
            {
                it -> requestFocus(it)
            }
        )

        // Search button
        Button(
            onClick = { onSearch(query) },
            modifier = Modifier
                .fillMaxWidth()
                .padding(8.dp)
        ) {
            Text("Search")
        }

        // Back button
        Button(
            onClick = { onBack() },
            modifier = Modifier
                .fillMaxWidth()
                .padding(8.dp)
        ) {
            Text("Back to Home")
        }
    }
}