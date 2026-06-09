#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(void) {
    int n, i, j, valor;

    printf("Digite o valor de n: ");
    scanf("%d", &n);
    if (n < 1) {
        printf("Valor inválido");
    }
    else {
        i = 0;
        while (i < n) {
            valor = 1;
            j = 0;
            while (j < i + 1) {
                printf("%d", valor);
                printf(" ");
                valor = valor * (i - j) / (j + 1);
                j = j + 1;
            }
            printf("\n");
            i = i + 1;
        }
    }

return 0;
}