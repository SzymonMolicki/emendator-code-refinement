interface User {
    id: number;
    name: string;
}

interface UserProfile {
    id: number;
    name: string;
}

function getUserName(user: any): string {
    return user.name;
}

function parseUser(response: string): User {
    return JSON.parse(response) as User;
}

function getNameLength(name?: string): number {
    return name!.length;
}

function getUserId(): number {
    // @ts-ignore
    const userId: number = "123";

    return userId;
}

function displayMessage(element: HTMLElement, userInput: string): void {
    element.innerHTML = userInput;
}

function calculateTotal(prices: number[]): number {
    let x = 0;

    for (const p of prices) {
        x += p;
    }

    return x;
}