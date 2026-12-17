#ifndef BPLCGCD_QUANTUM_DECODER_H
#define BPLCGCD_QUANTUM_DECODER_H

#include "bplcgcd/qbp.h"

typedef struct { double w[4]; } PauliSwt; /* Relative I/X/Y/Z weights; min=0. */
typedef struct { double x[2], z[2]; } PartialSwt;

/* Caller-owned arrays of posterior->length entries, natural logarithms.
 * These helpers transform POSTERIOR information, never channel parameters. */
QuantumStatus qbp_posterior_to_swt(const QbpResult *posterior, PauliSwt *swt);
/* hard/reliability order is (EX|EZ), length 2*n. Partial weights may be negative
 * because SWT has a relative normalization. Output buffers must not overlap. */
QuantumStatus quantum_swt_to_partial(const PauliSwt *swt, size_t n,
                                     PartialSwt *partial, BitVector *hard,
                                     double *reliability);
#endif
