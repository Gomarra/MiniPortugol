#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(void) {
    int a;
    int b;
    int c;

    printf("Digite os lados a, b e c: ");
    scanf("%d", &a);
    scanf("%d", &b);
    scanf("%d", &c);
    if (a < 1) {
        printf("Medidas inválidas");
    }
    else {
        if (b < 1) {
            printf("Medidas inválidas caralho");
        }
        else {
            if (c < 1) {
                printf("Medidas inválidas");
            }
            else {
                if (a + b > c) {
                    if (a + c > b) {
                        if (b + c > a) {
                            if (a == b) {
                                if (b == c) {
                                    printf("Triângulo equilátero válido");
                                }
                                else {
                                    printf("Triângulo isósceles válido");
                                }
                            }
                            else {
                                if (a == c) {
                                    printf("Triângulo isósceles válido");
                                }
                                else {
                                    if (b == c) {
                                        printf("Triângulo isósceles válido");
                                    }
                                    else {
                                        printf("Triângulo escaleno válido");
                                    }
                                }
                            }
                        }
                        else {
                            printf("Medidas inválidas");
                        }
                    }
                    else {
                        printf("Medidas inválidas");
                    }
                }
                else {
                    printf("Medidas inválidas");
                }
            }
        }
    }

return 0;
}