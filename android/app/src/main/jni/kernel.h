/* kernel.h - just enough of the RISC OS C library's kernel.h for the game
   to compile on Android.  platform.c supplies the two functions. */
#ifndef PP_KERNEL_H
#define PP_KERNEL_H

typedef struct { int r[10]; } _kernel_swi_regs;
typedef struct { int errnum; char errmess[252]; } _kernel_oserror;

_kernel_oserror *_kernel_swi(int no, _kernel_swi_regs *in, _kernel_swi_regs *out);
int _kernel_oswrch(int ch);

#endif
