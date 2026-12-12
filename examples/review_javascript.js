function displayMessage(userInput) {
    document.getElementById("message").innerHTML = userInput;
}

function isAdmin(roleId) {
    return roleId == 1;
}

async function saveAll(items, saveItem) {
    items.forEach(async (item) => {
        await saveItem(item);
    });
}

function getQuantity(inputQuantity) {
    return inputQuantity || 1;
}

function startMonitoring(callback) {
    setInterval(callback, 1000);
}

function calculateTotal(prices) {
    var x = 0;

    for (var p of prices) {
        x += p;
    }

    return x;
}