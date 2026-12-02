#!/bin/sh
# A3-prep: build fold-0 inputs in batches of 3 texts (each run < 5 min, 4 workers)
cd "/c/Users/House Computer/Desktop/Voynich manuscript"
for b in \
 "null_line_shuffle,null_line_shuffle_r1,null_line_shuffle_r2" \
 "null_line_shuffle_r3,null_glyph_markov,null_glyph_markov_r1" \
 "null_glyph_markov_r2,null_glyph_markov_r3,null_token_bag" \
 "null_token_bag_r1,plant_homophonic_italian,plant_homophonic_latin" \
 "plant_nomenclator_italian,plant_nomenclator_latin,plant_slotted_italian" \
 "plant_slotted_latin,plant_verbose_italian,plant_verbose_latin" \
 "plant_naibbe_italian,plant_naibbe_italian_s409,plant_naibbe_latin" \
 "plant_naibbe_latin_s409"; do
  echo "== $b $(date +%T)"
  timeout 295 uv run python experiments/A3/make_inputs.py --texts "$b" --workers 4 2>&1 | tail -2
done
echo "ALL DONE $(date +%T)"
