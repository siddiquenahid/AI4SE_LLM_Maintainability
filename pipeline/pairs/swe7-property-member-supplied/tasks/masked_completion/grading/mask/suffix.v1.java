}

	/*
	 * Hibernate ORM doesn't have any metadata for this property,
	 * which means this property is transient.
	 * We don't need to worry about JPA's access type.
	 */
	private Member getPropertyMemberUsingReflectionFromThisType(
			XProperty methodAccessXProperty, XProperty fieldAccessXProperty) {
		if ( methodAccessXProperty != null ) {
			// Method access is available. Get values from the getter.
			return PojoCommonsAnnotationsHelper.getUnderlyingMember( methodAccessXProperty );
		}
		else if ( fieldAccessXProperty != null ) {
			// Method access is not available, but field access is. Get values directly from the field.
			return PojoCommonsAnnotationsHelper.getUnderlyingMember( fieldAccessXProperty );
		}
		else {
			// Neither method access nor field access is available.
			// The property is not declared in this type.
			return null;
		}
	}

	private Member getPropertyMemberFromParentTypes(String propertyName) {
		// TODO HSEARCH-3056 remove lambdas if possible
		return getAscendingSuperTypes()
				.skip( 1 ) // Ignore self
				.map( type -> type.getPropertyOrNull( propertyName ) )
				.filter( Objects::nonNull )
				.findFirst()
				.map( HibernateOrmClassPropertyModel::getMember )
				.orElse( null );
	}
}
