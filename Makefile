apply:
	kubectl apply -f manifests/

delete:
	kubectl delete -f manifests/ --ignore-not-found

watch:
	kubectl -n llm get hpa,pods -w
