from flask import request, jsonify
from services.session_service import create_session, update_session_state
from db.neo4j_client import Neo4jClient

def register_variant_routes(app):
    """Register routes for variant search functionality"""
    
    @app.route('/api/variant-search', methods=['POST'])
    def variant_search_route():
        """Search for a variant and return associated genes"""
        data = request.json
        variant_name = data.get('variant_name')
        
        if not variant_name:
            return jsonify({"error": "No variant name provided"}), 400
        
        try:
            # Create a session for tracking this search
            session_id = create_session()
            
            # Update session with the variant search info
            update_session_state(
                app,
                session_id,
                isProcessing=True,
                isReady=False,
                progress=0,
                currentStage="Searching for variant",
                variant_name=variant_name
            )
            
            # Connect to Neo4j
            neo4j_client = Neo4jClient()
            
            # Execute the query - removed LIMIT to get all genes
            query = """
            MATCH p=(gp:gene_protein)-[:variant]->(gv:gene_variant)
            WHERE gv.name CONTAINS $variant_name
            RETURN DISTINCT gp.name as gene_name, gp.id as gene_id, 
                   gv.name as variant_name, gv.id as variant_id,
                   type(relationships(p)[0]) as relationship_type
            """
            
            # Execute the query
            results = neo4j_client.execute_query(query, {"variant_name": variant_name})
            
            app.logger.info(f"Found {len(results)} raw results for variant {variant_name}")
            
            # Process the results - use a dictionary to eliminate duplicates by gene_name + variant_name
            gene_variants_dict = {}
            for record in results:
                gene_name = record.get("gene_name", "Unknown Gene")
                variant_name = record.get("variant_name", "Unknown Variant")
                # Create a unique key combining gene name and variant name
                unique_key = f"{gene_name}_{variant_name}"
                
                # Only add if we haven't seen this combination yet
                if unique_key not in gene_variants_dict:
                    gene_variants_dict[unique_key] = {
                        "gene": gene_name,
                        "gene_id": record.get("gene_id", ""),
                        "variant": variant_name,
                        "variant_id": record.get("variant_id", ""),
                        "relationship": record.get("relationship_type", "variant")
                    }
            
            # Convert dictionary to list
            gene_variants = list(gene_variants_dict.values())
            
            app.logger.info(f"After deduplication: {len(gene_variants)} unique gene-variant pairs")
            
            # Close Neo4j connection
            neo4j_client.close()
            
            # Update session to indicate completion
            update_session_state(
                app,
                session_id,
                isProcessing=False,
                isReady=True,
                progress=100,
                currentStage="Search complete"
            )
            
            return jsonify({
                "session_id": session_id,
                "message": "Variant search completed",
                "genes": gene_variants,
                "query": variant_name
            })
            
        except Exception as e:
            error_msg = f"Error during variant search: {str(e)}"
            app.logger.error(error_msg)
            return jsonify({"error": error_msg}), 500
    
    @app.route('/api/variant-history', methods=['GET'])
    def get_variant_history_route():
        """Get history of previously searched variants"""
        # This would normally fetch from a database
        # For now, return a simple success message
        # In a real implementation, you would track and store search history
        
        return jsonify({
            "history": []  # This would be populated from user session/database
        })
    
    @app.route('/api/gene-analysis/<gene_id>', methods=['GET'])
    def get_gene_analysis_route(gene_id):
        """Get comprehensive analysis for a specific gene"""
        if not gene_id:
            return jsonify({"error": "No gene ID provided"}), 400
            
        try:
            # Connect to Neo4j
            neo4j_client = Neo4jClient()
            
            # Fetch biological processes associated with the gene
            bio_process_query = """
            MATCH (gp:gene_protein {id: $gene_id})-[:bioprocess_protein]-(bp:biological_process)
            RETURN DISTINCT bp.name as name, bp.id as id, bp.source as source
            """
            
            bio_processes = neo4j_client.execute_query(bio_process_query, {"gene_id": gene_id})
            
            # Fetch molecular functions associated with the gene
            mol_func_query = """
            MATCH (gp:gene_protein {id: $gene_id})-[:molfunc_protein]-(mf:molecular_function)
            RETURN DISTINCT mf.name as name, mf.id as id, mf.source as source
            """
            
            mol_functions = neo4j_client.execute_query(mol_func_query, {"gene_id": gene_id})
            
            # Fetch pathways associated with the gene
            pathway_query = """
            MATCH (gp:gene_protein {id: $gene_id})-[:pathway_protein]-(p:pathway)
            RETURN DISTINCT p.name as name, p.id as id, p.source as source
            """
            
            pathways = neo4j_client.execute_query(pathway_query, {"gene_id": gene_id})
            
            # Fetch diseases associated with the gene
            disease_query = """
            MATCH (gp:gene_protein {id: $gene_id})-[:disease_protein]-(d:disease)
            RETURN DISTINCT d.name as name, d.id as id, d.source as source
            """
            
            diseases = neo4j_client.execute_query(disease_query, {"gene_id": gene_id})
            
            # Fetch drugs associated with the gene - fixed path reference
            drug_query = """
            MATCH p=(gp:gene_protein {id: $gene_id})-[:drug_protein]-(d:drug)
            RETURN DISTINCT d.name as name, d.id as id, d.source as source, 
                   d.smiles as smiles, type(relationships(p)[0]) as relationship_type
            """
            
            drugs = neo4j_client.execute_query(drug_query, {"gene_id": gene_id})
            
            # Fetch phenotypes associated with the gene
            phenotype_query = """
            MATCH (gp:gene_protein {id: $gene_id})-[:phenotype_protein]-(p:`effect/phenotype`)
            RETURN DISTINCT p.name as name, p.id as id, p.source as source
            """
            
            phenotypes = neo4j_client.execute_query(phenotype_query, {"gene_id": gene_id})
            
            # Fetch anatomical locations associated with the gene
            anatomy_query = """
            MATCH (gp:gene_protein {id: $gene_id})-[r:anatomy_protein_present|anatomy_protein_absent]-(a:anatomy)
            RETURN DISTINCT a.name as name, a.id as id, a.source as source, 
                   type(r) as relationship_type
            """
            
            anatomies = neo4j_client.execute_query(anatomy_query, {"gene_id": gene_id})
            
            # Fetch exposures associated with the gene
            exposure_query = """
            MATCH (gp:gene_protein {id: $gene_id})-[:exposure_protein]-(e:exposure)
            RETURN DISTINCT e.name as name, e.id as id, e.source as source
            """
            
            exposures = neo4j_client.execute_query(exposure_query, {"gene_id": gene_id})
            
            # Get gene information
            gene_query = """
            MATCH (gp:gene_protein {id: $gene_id})
            RETURN DISTINCT gp.name as name, gp.id as id, gp.source as source
            """
            
            gene_info = neo4j_client.execute_query(gene_query, {"gene_id": gene_id})
            gene_name = gene_info[0]['name'] if gene_info else "Unknown Gene"
            
            # Close Neo4j connection
            neo4j_client.close()
            
            # Construct the complete gene analysis
            analysis = {
                "gene": {
                    "id": gene_id,
                    "name": gene_name,
                    "info": gene_info[0] if gene_info else {}
                },
                "biological_processes": bio_processes,
                "molecular_functions": mol_functions,
                "pathways": pathways,
                "diseases": diseases,
                "drugs": drugs,
                "phenotypes": phenotypes,
                "anatomies": anatomies,
                "exposures": exposures
            }
            
            return jsonify({
                "analysis": analysis,
                "counts": {
                    "biological_processes": len(bio_processes),
                    "molecular_functions": len(mol_functions),
                    "pathways": len(pathways),
                    "diseases": len(diseases),
                    "drugs": len(drugs),
                    "phenotypes": len(phenotypes),
                    "anatomies": len(anatomies),
                    "exposures": len(exposures)
                }
            })
            
        except Exception as e:
            error_msg = f"Error retrieving gene analysis: {str(e)}"
            app.logger.error(error_msg)
            return jsonify({"error": error_msg}), 500
    
    @app.route('/api/variant-details/<variant_name>', methods=['GET'])
    def get_variant_details_route(variant_name):
        """Get detailed information about a specific variant"""
        if not variant_name:
            return jsonify({"error": "No variant name provided"}), 400
            
        try:
            # Connect to Neo4j
            neo4j_client = Neo4jClient()
            
            # Query to get detailed information about the variant
            query = """
            MATCH p=(gp:gene_protein)-[:variant]->(gv:gene_variant)
            WHERE gv.name CONTAINS $variant_name
            RETURN gp.name as gene_name, gp.id as gene_id, 
                   gv.name as variant_name, gv.id as variant_id,
                   type(relationships(p)[0]) as relationship_type,
                   properties(relationships(p)[0]) as relationship_properties
            """
            
            results = neo4j_client.execute_query(query, {"variant_name": variant_name})
            
            # Process the results
            gene_variants_dict = {}
            for record in results:
                gene_name = record.get("gene_name", "Unknown Gene")
                variant_name = record.get("variant_name", "Unknown Variant")
                # Create a unique key combining gene name and variant name
                unique_key = f"{gene_name}_{variant_name}"
                
                # Only add if we haven't seen this combination yet
                if unique_key not in gene_variants_dict:
                    gene_variants_dict[unique_key] = {
                        "gene": gene_name,
                        "gene_id": record.get("gene_id", ""),
                        "variant": variant_name,
                        "variant_id": record.get("variant_id", ""),
                        "relationship": record.get("relationship_type", "variant"),
                        "relationship_properties": record.get("relationship_properties", {})
                    }
            
            # Convert dictionary to list
            gene_variants = list(gene_variants_dict.values())
            
            app.logger.info(f"Variant details query: found {len(results)} raw results, {len(gene_variants)} after deduplication")
            
            # Close Neo4j connection
            neo4j_client.close()
            
            return jsonify({
                "variant_name": variant_name,
                "genes": gene_variants,
                "count": len(gene_variants)
            })
            
        except Exception as e:
            error_msg = f"Error retrieving variant details: {str(e)}"
            app.logger.error(error_msg)
            return jsonify({"error": error_msg}), 500 