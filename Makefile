.PHONY: run validate charts analysis dashboard psql down

run:
	./scripts/run_all.sh

validate:
	./scripts/validate_project.sh

charts:
	python3 scripts/render_charts.py

analysis:
	for f in 02_data_quality 03_eda 04_basic_analysis 05_genre_analysis 06_director_analysis \
	         07_actor_analysis 08_trend_analysis 09_advanced_analysis 11_performance_comparison \
	         12_portfolio_findings; do \
	    docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U postgres -d movie_analytics -f /sql/$$f.sql || exit 1; \
	done

dashboard:
	docker compose up -d --wait postgres
	docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U postgres -d movie_analytics -f /sql/14_dashboard.sql
	docker compose --profile dashboard up -d metabase
	python3 scripts/setup_metabase.py

psql:
	docker compose exec postgres psql -U postgres -d movie_analytics

down:
	docker compose --profile dashboard down
