#include <stdio.h>
#include <stdlib.h>
#include <string.h>

void copy_message(const char *user_input) {
    char buffer[16];

    strcpy(buffer, user_input);
    printf("%s\n", buffer);
}

int calculate_average(int total, int count) {
    return total / count;
}

void process_data(void) {
    int *data = malloc(100 * sizeof(int));

    data[0] = 10;
    printf("%d\n", data[0]);
}

int calculate_total(int prices[], int size) {
    int x = 0;

    for (int i = 0; i < size; i++) {
        x += prices[i];
    }

    return x;
}