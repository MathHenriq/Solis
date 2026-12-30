/* De cada lugar onde se anda, desenha só a profundidade nas seis direções e marca os pontos que ninguém tapa.
   gcc -O3 -march=native -ffast-math -shared -fPIC -o visto.so visto.c -lpthread */
#include <math.h>
#include <pthread.h>
#include <stdlib.h>
#include <string.h>
#define R 1024
#define PERTO .04f
typedef struct { const float *p; const unsigned *t; const float *o; long nv, nt; int no, i, passo; unsigned char *v; } Job;
static const int E[6][3] = {{0,1,2},{0,1,2},{1,2,0},{1,2,0},{2,0,1},{2,0,1}};
static void *vai(void *q) {
  Job *j = q; float *z = malloc(sizeof(float) * R * R), *c = malloc(sizeof(float) * 3 * j->nv);
  for (int k = j->i; k < j->no; k += j->passo) for (int f = 0; f < 6; f++) {
    const float *o = j->o + 3 * k, s = f & 1 ? -1 : 1; const int *e = E[f];
    for (long i = 0; i < j->nv; i++) { const float *p = j->p + 3 * i; c[3*i] = p[e[1]] - o[e[1]]; c[3*i+1] = p[e[2]] - o[e[2]]; c[3*i+2] = s * (p[e[0]] - o[e[0]]); }
    memset(z, 0, sizeof(float) * R * R);                                   /* guarda 1/distância: 0 é o infinito */
    for (long i = 0; i < j->nt; i++) {
      const float *a = c + 3L * j->t[3*i], *b = c + 3L * j->t[3*i+1], *d = c + 3L * j->t[3*i+2];
      if (a[2] < PERTO || b[2] < PERTO || d[2] < PERTO) continue;          /* quem corta o olho não tapa: na dúvida, o de trás fica */
      if ((a[0] > a[2] && b[0] > b[2] && d[0] > d[2]) || (a[0] < -a[2] && b[0] < -b[2] && d[0] < -d[2]) || (a[1] > a[2] && b[1] > b[2] && d[1] > d[2]) || (a[1] < -a[2] && b[1] < -b[2] && d[1] < -d[2])) continue;
      float wa = 1 / a[2], wb = 1 / b[2], wd = 1 / d[2], h = R * .5f;
      float ax = (a[0]*wa + 1)*h, ay = (a[1]*wa + 1)*h, bx = (b[0]*wb + 1)*h, by = (b[1]*wb + 1)*h, dx = (d[0]*wd + 1)*h, dy = (d[1]*wd + 1)*h;
      float ar = (bx-ax)*(dy-ay) - (by-ay)*(dx-ax); if (fabsf(ar) < 1e-7f) continue; ar = 1 / ar;
      int x0 = (int)fmaxf(0, ceilf(fminf(ax, fminf(bx, dx)) - .5f)), x1 = (int)fminf(R - 1, floorf(fmaxf(ax, fmaxf(bx, dx)) - .5f));
      int y0 = (int)fmaxf(0, ceilf(fminf(ay, fminf(by, dy)) - .5f)), y1 = (int)fminf(R - 1, floorf(fmaxf(ay, fmaxf(by, dy)) - .5f));
      for (int y = y0; y <= y1; y++) { float py = y + .5f, *l = z + (long)y * R;
        for (int x = x0; x <= x1; x++) { float px = x + .5f, u = ((px-ax)*(dy-ay) - (py-ay)*(dx-ax)) * ar, v = ((bx-ax)*(py-ay) - (by-ay)*(px-ax)) * ar;
          if (u < 0 || v < 0 || u + v > 1) continue; float w = wa + u*(wb-wa) + v*(wd-wa); if (w > l[x]) l[x] = w; } }
    }
    for (long i = 0; i < j->nv; i++) {
      const float *a = c + 3*i; if (j->v[i] || a[2] < .01f || fabsf(a[0]) > a[2] || fabsf(a[1]) > a[2]) continue;
      int x = (int)((a[0]/a[2] + 1) * R * .5f), y = (int)((a[1]/a[2] + 1) * R * .5f), ok = 0; float d = a[2], w = 1 / (d - .03f - d * .006f > .01f ? d - .03f - d * .006f : .01f);
      for (int m = -1; m <= 1 && !ok; m++) for (int n = -1; n <= 1; n++) { int X = x + n, Y = y + m; if (X >= 0 && Y >= 0 && X < R && Y < R && z[(long)Y*R + X] <= w) { ok = 1; break; } }
      if (ok) j->v[i] = 1;
    }
  }
  free(z); free(c); return 0;
}
void visto(const float *p, long nv, const unsigned *t, long nt, const float *o, int no, int fios, unsigned char *v) {
  pthread_t h[16]; Job j[16]; unsigned char *m = calloc(nv, fios);
  for (int i = 0; i < fios; i++) { j[i] = (Job){p, t, o, nv, nt, no, i, fios, m + nv * i}; pthread_create(&h[i], 0, vai, &j[i]); }
  for (int i = 0; i < fios; i++) pthread_join(h[i], 0);
  for (int i = 0; i < fios; i++) for (long k = 0; k < nv; k++) v[k] |= m[nv * i + k];
  free(m);
}
