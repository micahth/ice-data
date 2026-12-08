-- In which facility states is recorded detention ADP highest in each period?
SELECT period, state, adp, adp_per_100k, book_ins,
       DENSE_RANK() OVER (PARTITION BY period ORDER BY adp DESC) AS adp_rank
FROM detention_by_state ORDER BY period, adp_rank, state;
