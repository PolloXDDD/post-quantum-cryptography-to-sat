/* Optional forward test only. Link against the documented PQClean revision.
   All-zero test entropy is public. Only the public polynomial is exported. */
#include "inner.h"
void test_falcon(int8_t *components, uint16_t *h) {
    uint8_t seed[48] = {0};
    union { uint64_t alignment; uint8_t buf[FALCON_KEYGEN_TEMP_9]; } tmp;
    inner_shake256_context sc;
    inner_shake256_init(&sc);
    inner_shake256_inject(&sc,seed,sizeof(seed));
    inner_shake256_flip(&sc);
    PQCLEAN_FALCON512_CLEAN_keygen(&sc, components, components+512,
                                   components+1024,components+1536,h,9,tmp.buf);
    inner_shake256_ctx_release(&sc);
}
